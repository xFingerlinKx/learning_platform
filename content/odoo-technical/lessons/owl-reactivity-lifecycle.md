---
title: Реактивность и жизненный цикл OWL-компонента — useState, Proxy, Fiber
slug: owl-reactivity-lifecycle
direction: odoo-technical
module: frontend
order: 40
level: advanced
kind: lesson
est_minutes: 22
summary: 'Реактивность OWL: useState и Proxy, ComponentNode, Fiber, жизненный цикл компонента и батчинг рендера в owl.js.'
outcomes:
- 'Реактивность изнутри: reactive(), четыре WeakMap и Proxy'
- useState(), batched() и авто-подписка на пропсы
- ComponentNode и регистрация хуков жизненного цикла
- Fiber, RootFiber, счётчик counter и Scheduler
prerequisites: []
tags:
- owl
- reactivity
- usestate
- frontend
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
status: published
updated: 2026-12-27
lang: ru
---

::: note
**Модуль 8 · Урок 44** · \~20–25 минут чтения · модуль 8 «QWeb, ассеты, OWL, patch, сервисы». Весь код взят из `odoo/odoo`, ветка `19.0` (HEAD `1241ce36` на 24.12.2026), файл `addons/web/static/lib/owl/owl.js`. Номера строк привязаны к этому коммиту.
:::

## 1. Зачем разбираться в реактивности и Fiber OWL на уровне исходников

В Odoo 19 весь веб-клиент — от `FormController` и `ListRenderer` до диалогов, chatter и POS — построен на OWL 2 (бандл лежит прямо в `addons/web/static/lib/owl/owl.js`). На практике именно непонимание внутренней механики реактивности и планировщика рендера порождает самые неприятные баги на проде:

- **«Поменял state — UI не обновился»**: положили в `useState` объект `Date` или экземпляр кастомного класса, деструктурировали поле в `setup()`, либо мутировали исходный raw-объект в обход прокси.
- **«Лишние ререндеры и тормоза на больших списках»**: не использовали `markRaw()` для неизменяемых справочников или не понимают, как OWL батчит мутации между родителем и ребёнком.
- **«Гонки в `onWillStart` / `onWillUpdateProps` и рассинхрон DOM»**: не ясно, почему DOM не меняется, пока async-хук одного глубокого потомка не резолвится, и в каком именно порядке отрабатывают `onWillPatch`, `onMounted`, `onPatched`, `onWillUnmount` и `onWillDestroy`.
- **«Загадочные утечки подписок и рендер уничтоженного компонента»**: как общий `reactive()`-стор из сервиса уведомляет только живые компоненты и чистит ссылки без утечек памяти.

Сегодня пройдём всю цепочку от записи `this.state.count++` до вызова `node._patch()` в следующем кадре браузера — строго по исходникам `owl.js`.

---

## 2. Реактивность изнутри: `reactive()`, четыре `WeakMap` и `Proxy`

### 2.1. Какие типы вообще могут стать реактивными

В `addons/web/static/lib/owl/owl.js` (строки 1968–2003) OWL сразу ограничивает список поддерживаемых типов:

```javascript
// addons/web/static/lib/owl/owl.js:1968-2003
const SUPPORTED_RAW_TYPES = ["Object", "Array", "Set", "Map", "WeakMap"];
const COLLECTION_RAW_TYPES = ["Set", "Map", "WeakMap"];

function rawType(obj) {
    return objectToString.call(toRaw(obj)).slice(8, -1);
}
function canBeMadeReactive(value) {
    if (typeof value !== "object") {
        return false;
    }
    return SUPPORTED_RAW_TYPES.includes(rawType(value));
}
function possiblyReactive(val, cb) {
    return canBeMadeReactive(val) ? reactive(val, cb) : val;
}
```

**Разбор по строкам:**

- `objectToString.call(toRaw(obj)).slice(8, -1)` извлекает внутренний тег `[[Class]]` из `"[object RawType]"`. Для `null` это `"Null"`, для `Date` — `"Date"`, для `RegExp` — `"RegExp"`, для `Promise` — `"Promise"`. Ни один из них не входит в `SUPPORTED_RAW_TYPES`, поэтому `canBeMadeReactive` вернёт `false`.
- Зато экземпляр обычного ES-класса (без переопределённого `Symbol.toStringTag`) даёт `"[object Object]"` — он **может** быть обёрнут в `Proxy` (если его не исключили через `markRaw`).
- `markRaw(value)` (строки 2011–2014) кладёт объект в `skipped = new WeakSet()`, а `toRaw(value)` (строки 2021–2023) возвращает исходный объект из `targets.get(value)`.

### 2.2. Четыре `WeakMap` и фабрика `reactive(target, callback)`

Вся графовая структура подписок в OWL держится на четырёх `WeakMap` (строки 2024, 2075, 2116–2117) — благодаря этому сборщик мусора сам освобождает и объекты, и колбэки:

1. `targets`: `proxy → rawTarget` — позволяет по любому прокси мгновенно получить исходный объект (`toRaw`) и проверить, является ли объект уже реактивным.
2. `reactiveCache`: `rawTarget → WeakMap(callback → proxy)` — кэширует пару «объект + наблюдатель», чтобы повторное чтение одного и того же вложенного объекта возвращало **тот же самый** экземпляр `Proxy`.
3. `targetToKeysToCallbacks`: `rawTarget → Map(key → Set(callback))` — прямой индекс: кто подписан на какой ключ данного объекта.
4. `callbacksToTargets`: `callback → Set(rawTarget)` — обратный индекс: какие объекты наблюдает данный колбэк (нужен для мгновенной очистки всех подписок).

Посмотрим на саму функцию `reactive()` (строки 2145–2170):

```javascript
// addons/web/static/lib/owl/owl.js:2145-2170
function reactive(target, callback = NO_CALLBACK) {
    if (!canBeMadeReactive(target)) {
        throw new OwlError(`Cannot make the given value reactive`);
    }
    if (skipped.has(target)) {
        return target;
    }
    if (targets.has(target)) {
        // target is reactive, create a reactive on the underlying object instead
        return reactive(targets.get(target), callback);
    }
    if (!reactiveCache.has(target)) {
        reactiveCache.set(target, new WeakMap());
    }
    const reactivesForTarget = reactiveCache.get(target);
    if (!reactivesForTarget.has(callback)) {
        const targetRawType = rawType(target);
        const handler = COLLECTION_RAW_TYPES.includes(targetRawType)
            ? collectionsProxyHandler(target, callback, targetRawType)
            : basicProxyHandler(callback);
        const proxy = new Proxy(target, handler);
        reactivesForTarget.set(callback, proxy);
        targets.set(proxy, target);
    }
    return reactivesForTarget.get(callback);
}
```

**Ключевой трюк на строках 2152–2155:** если в `reactive(proxy, otherCb)` передать уже реактивный объект (например, общий стор из сервиса, созданный через `reactive({ items: [] })` с `NO_CALLBACK`), OWL **не** делает прокси поверх прокси. Он достаёт исходный `rawTarget = targets.get(target)` и строит **независимый прокси** для `otherCb`. Именно поэтому 10 компонентов могут вызвать `useState(service.store)`, читать разные ключи и получать уведомления строго по своим ключам!

### 2.3. Ловушки `basicProxyHandler`: ленивый `get` и умный `set`

```javascript
// addons/web/static/lib/owl/owl.js:2177-2223
function basicProxyHandler(callback) {
    return {
        get(target, key, receiver) {
            // non-writable non-configurable properties cannot be made reactive
            const desc = Object.getOwnPropertyDescriptor(target, key);
            if (desc && !desc.writable && !desc.configurable) {
                return Reflect.get(target, key, receiver);
            }
            observeTargetKey(target, key, callback);
            return possiblyReactive(Reflect.get(target, key, receiver), callback);
        },
        set(target, key, value, receiver) {
            const hadKey = objectHasOwnProperty.call(target, key);
            const originalValue = Reflect.get(target, key, receiver);
            const ret = Reflect.set(target, key, toRaw(value), receiver);
            if (!hadKey && objectHasOwnProperty.call(target, key)) {
                notifyReactives(target, KEYCHANGES);
            }
            if (originalValue !== Reflect.get(target, key, receiver) ||
                (key === "length" && Array.isArray(target))) {
                notifyReactives(target, key);
            }
            return ret;
        },
        deleteProperty(target, key) {
            const ret = Reflect.deleteProperty(target, key);
            notifyReactives(target, KEYCHANGES);
            notifyReactives(target, key);
            return ret;
        },
        ownKeys(target) {
            observeTargetKey(target, KEYCHANGES, callback);
            return Reflect.ownKeys(target);
        },
        has(target, key) {
            observeTargetKey(target, KEYCHANGES, callback);
            return Reflect.has(target, key);
        },
    };
}
```

**Что здесь критически важно:**

- **Ленивость:** при создании `reactive(bigTree, cb)` OWL оборачивает только корень. Вложенные объекты/массивы превращаются в `Proxy` только в момент чтения через `get` (строка 2186: `possiblyReactive(..., callback)`).
- **Разворачивание на записи:** строка 2191 записывает `toRaw(value)`, поэтому внутри raw-объекта никогда не застревают чужие прокси.
- **Символ `KEYCHANGES`** (строка 1959): `Object.keys()`, `for..in` (ловушка `ownKeys`) и оператор `key in obj` (ловушка `has`) подписываются на служебный символ `KEYCHANGES`. Он срабатывает при добавлении нового ключа (`!hadKey`) или `delete`. При этом `Object.hasOwnProperty` ходит через `getOwnPropertyDescriptor`, который специально **не** подписывается (см. комментарий на строках 2135–2138).
- **Особый случай `Array.length`** (строки 2198–2200): при `arr.push(x)` движок JS сначала добавляет элемент, неявно меняет `target.length`, а потом вызывает `set(target, "length", newLen)` — в этот момент `originalValue` уже равен новому значению! Поэтому для `key === "length"` на массивах оптимизация `originalValue !== newValue` принудительно отключена.

### 2.4. Одноразовая модель подписок (one-shot)

Посмотрите на `notifyReactives` и `clearReactivesForCallback` (строки 2060–2099):

```javascript
// addons/web/static/lib/owl/owl.js:2060-2099
function notifyReactives(target, key) {
    const keyToCallbacks = targetToKeysToCallbacks.get(target);
    if (!keyToCallbacks) {
        return;
    }
    const callbacks = keyToCallbacks.get(key);
    if (!callbacks) {
        return;
    }
    // Loop on copy because clearReactivesForCallback will modify the set in place
    for (const callback of [...callbacks]) {
        clearReactivesForCallback(callback);
        callback();
    }
}
```

Как только сработал хотя бы один наблюдаемый ключ, OWL **сначала целиком стирает все подписки этого `callback`** по всем объектам (через обратный индекс `callbacksToTargets`), и только потом вызывает `callback()`.

::: warning
**Зачем так сделано?** OWL не приходится вручную вычислять «дифф зависимостей» между рендерами. Если в шаблоне `t-if="state.expanded"` стало `false`, то в следующем рендере `state.heavyDetails` просто не будет прочитано — и подписка на него исчезнет автоматически. Минус: если вы прочитали `state.x` один раз в `setup()`, а не в шаблоне/`onWillRender`, после первого же уведомления подписка пропадёт навсегда.
:::

---

## 3. `useState()`, `batched()` и авто-подписка на пропсы

Теперь свяжем низкоуровневый `reactive()` с компонентом.

```javascript
// addons/web/static/lib/owl/owl.js:263-273
function batched(callback) {
    let scheduled = false;
    return async (...args) => {
        if (!scheduled) {
            scheduled = true;
            await Promise.resolve();
            scheduled = false;
            callback(...args);
        }
    };
}
```

```javascript
// addons/web/static/lib/owl/owl.js:2426-2442
function useState(state) {
    const node = getCurrent();
    let render = batchedRenderFunctions.get(node);
    if (!render) {
        const wrapper = { fn: batched(node.render.bind(node, false)) };
        render = (...args) => wrapper.fn(...args);
        batchedRenderFunctions.set(node, render);
        // manual implementation of onWillDestroy to break cyclic dependency
        node.willDestroy.push(cleanupRenderAndReactives.bind(null, wrapper, render));
    }
    return reactive(state, render);
}
const NO_OP = () => { };
function cleanupRenderAndReactives(wrapper, render) {
    wrapper.fn = NO_OP;
    clearReactivesForCallback(render);
}
```

**Разбор механики:**

1. У каждого `ComponentNode` есть ровно **одна** общая функция-колбэк `render`, хранимая в `batchedRenderFunctions` (`WeakMap`). Даже если компонент вызывает `useState()` пять раз для разных объектов и сторов, все они используют один и тот же `render`.
2. `batched(...)` — это **первый уровень батчинга** (microtask): если в обработчике клика вы сделаете 50 присваиваний `this.state.a = 1; this.state.b = 2; ...`, то первое присваивание очистит подписки и поставит `scheduled = true` + `await Promise.resolve()`; остальные 49 присваиваний в том же синхронном стеке вообще не запланируют лишних вызовов `node.render(false)`.
3. `node.render.bind(node, false)` передаёт `deep = false`: изменение собственного state компонента **не** форсирует глубокий ререндер дочерних компонентов, чьи props не изменились (в отличие от ручного `this.render(true)`).
4. При уничтожении узла `cleanupRenderAndReactives` подменяет `wrapper.fn = NO_OP` и чистит все подписки — поэтому даже если `batched` уже поставил микрозадачу в очередь, она не вызовет рендер мёртвого компонента.
5. **Неочевидная магия с реактивными пропсами** — в конструкторе `ComponentNode` (строки 2471–2476) и в `updateAndRender` (строки 2605–2610):

```javascript
// addons/web/static/lib/owl/owl.js:2471-2476 (и аналогично 2605-2610)
for (const key in props) {
    const prop = props[key];
    if (prop && typeof prop === "object" && targets.has(prop)) {
        props[key] = useState(prop);
    }
}
```

Если родитель передал ребёнку реактивный объект в пропсах (`targets.has(prop) === true`), OWL **автоматически** вызывает `useState(prop)` от имени дочернего узла! Поэтому ребёнок начинает ререндериться при мутациях полей этого пропа сам, даже если не вызывал `useState` в своём `setup()`. Но если передать обычный (нереактивный) объект — авто-подписки не будет.

---

## 4. `ComponentNode` и регистрация хуков жизненного цикла

Сам класс `Component` в OWL почти пустой: вся «тяжёлая» машинерия живёт в обёртке `ComponentNode` (`this.__owl__`, строки 2443–2725).

У каждого узла есть 4 статуса:

- `0 /* NEW */` — создан, возможно идёт `onWillStart`, в DOM ещё не смонтирован.
- `1 /* MOUNTED */` — смонтирован в DOM (`this.bdom` есть).
- `2 /* CANCELLED */` — отменён до монтирования (например, родитель перерендерился и убрал этого ребёнка, пока тот ждал `onWillStart`).
- `3 /* DESTROYED */` — уничтожен.

В конструкторе `ComponentNode` (строки 2459–2481) происходит следующее:

```javascript
// addons/web/static/lib/owl/owl.js:2459-2481 (сокращено)
currentNode = this;
// ... копирование props, defaultProps, env, авто-useState для reactive props ...
this.component = new C(props, env, this);
const ctx = Object.assign(Object.create(this.component), { this: this.component });
this.renderFn = app.getTemplate(C.template).bind(this.component, ctx, this);
this.component.setup();
currentNode = null;
```

Именно глобальная переменная `currentNode` позволяет хукам `useState`, `onMounted`, `useService`, `useRef` понимать, к какому компоненту они привязаны, без передачи `this`. Как только `setup()` завершился, `currentNode = null` — поэтому вызов любого хука асинхронно (после `await` или в `setTimeout`) упадёт в `getCurrent()`.

### Как регистрируются хуки (строки 2773–2837)

Посмотрите внимательно на два сюрприза в реализации хуков:

```javascript
// addons/web/static/lib/owl/owl.js:2783-2828 (сокращено)
function onMounted(fn)      { ... node.mounted.push(...); }
function onWillPatch(fn)    { ... node.willPatch.unshift(...); }    // <-- UNSHIFT!
function onPatched(fn)      { ... node.patched.push(...); }
function onWillUnmount(fn)  { ... node.willUnmount.unshift(...); }  // <-- UNSHIFT!
function onWillDestroy(fn)  { ... node.willDestroy.push(...); }

function onWillRender(fn) {
    const node = getCurrent();
    const renderFn = node.renderFn;
    ...
    node.renderFn = () => {
        fn();
        return renderFn();
    };
}
function onRendered(fn) {
    const node = getCurrent();
    const renderFn = node.renderFn;
    ...
    node.renderFn = () => {
        const result = renderFn();
        fn();
        return result;
    };
}
```

1. **`onWillPatch` и `onWillUnmount` используют `unshift`**, а остальные массивы — `push`. То есть внутри одного компонента (или цепочки кастомных хуков) колбэки `onWillUnmount` и `onWillPatch` выполняются в **обратном порядке регистрации (LIFO)** — как стек очистки ресурсов!
2. **`onWillRender` и `onRendered` вообще не хранятся в массивах** — они оборачивают `node.renderFn`! Из этого следуют два практических вывода:
   - Если в компоненте дважды вызвали `onWillRender` (например, в базовом `setup()` и в патче), **второй зарегистрированный выполнится первым** (как внешняя обёртка), а `onRendered` — в порядке регистрации.
   - Чтение `this.state.foo` внутри `onWillRender` происходит прямо во время вызова `node.renderFn()`, поэтому подписывает компонент точно так же, как чтение в QWeb-шаблоне.

---

## 5. `Fiber`, `RootFiber`, счётчик `counter` и `Scheduler`

Это самая красивая часть архитектуры OWL 2: асинхронный рендер дерева компонентов с **атомарным синхронным патчем DOM**.

### 5.1. Дерево `Fiber` и счётчик `counter`

Каждый запуск рендера создаёт корневой `RootFiber` (или `MountFiber` для первичного монтирования). У корня есть `this.counter = 1` (строка 1836) — он считает, сколько узлов в этом дереве ещё не завершили свой `_render()`.

```javascript
// addons/web/static/lib/owl/owl.js:1785-1830 (сокращено)
if (parent) {
    this.deep = parent.deep;
    const root = parent.root;
    root.setCounter(root.counter + 1);   // дочерний fiber увеличил счётчик
    this.root = root;
    parent.children.push(this);
}
...
_render() {
    const node = this.node;
    const root = this.root;
    if (root) {
        try {
            this.bdom = true;
            this.bdom = node.renderFn(); // создаёт дочерние ComponentNode/Fiber!
        } catch (e) {
            node.app.handleError({ node, error: e });
        }
        root.setCounter(root.counter - 1);
    }
}
```

```javascript
// addons/web/static/lib/owl/owl.js:1902-1907
setCounter(newValue) {
    this.counter = newValue;
    if (newValue === 0) {
        this.node.app.scheduler.flush();
    }
}
```

Проследите за инвариантом:

- Родитель стартует с `counter = 1`.
- Внутри `node.renderFn()` шаблон встречает 2 дочерних компонента — для них создаются дочерние `Fiber`, счётчик становится `1 + 2 = 3`.
- Родитель завершает `_render()` → `counter` становится `2`. DOM **не тронут**!
- Дочерний компонент A делает `await rpc(...)` в `onWillStart` или `onWillUpdateProps` — пока промис не резолвится, `counter > 0`, и старый DOM на экране остаётся консистентным.
- Как только последний потомок закончил `_render()`, `counter` падает до `0` → вызывается `scheduler.flush()`.

### 5.2. Второй уровень батчинга: `ComponentNode.render()` и `Scheduler`

Посмотрите на `ComponentNode.render(deep)` (строки 2505–2551):

```javascript
// addons/web/static/lib/owl/owl.js:2529-2550
const fiber = makeRootFiber(this);
fiber.deep = deep;
this.fiber = fiber;
this.app.scheduler.addFiber(fiber);
await Promise.resolve();
if (this.status >= 2 /* CANCELLED */) {
    return;
}
if (this.fiber === fiber && (current || !fiber.parent)) {
    fiber.render();
}
```

**Зачем здесь ещё один `await Promise.resolve()`?** Представьте, что общий стор изменился, и на него подписаны и родитель, и ребёнок. Оба поставили рендер в один microtick. За время этого `await Promise.resolve()` родитель успевает начать рендер и «поглотить» файбер ребёнка в своё дерево (`makeChildFiber` выставит ребёнку `fiber.parent`). Когда микрозадача ребёнка просыпается на строке 2548, проверка `!fiber.parent` оказывается `false` — и ребёнок **не рендерится лишний раз** отдельно от родителя!

А если родитель всё-таки рендерится прямо сейчас, когда ребёнок вызывает `fiber.render()`, то `Fiber.render()` (строки 1796–1816) идёт вверх по `parent`: видя активный `current.fiber` у предка, он не запускает рендер сразу, а кладёт себя в `scheduler.delayedRenders` — чтобы выполниться после того, как предок дойдёт до `counter === 0`.

И наконец — **третий этап (кадр браузера)** в `Scheduler` (строки 5900–5961):

```javascript
// addons/web/static/lib/owl/owl.js:5900-5933 (сокращено)
flush() {
    if (this.delayedRenders.length) {
        let renders = this.delayedRenders;
        this.delayedRenders = [];
        for (let f of renders) {
            if (f.root && f.node.status !== 3 /* DESTROYED */ && f.node.fiber === f) {
                f.render();
            }
        }
    }
    if (this.frame === 0) {
        this.frame = this.requestAnimationFrame(() => this.processTasks());
    }
}
processTasks() {
    ...
    for (let node of this.cancelledNodes) { node._destroy(); }
    this.cancelledNodes.clear();
    for (let task of this.tasks) { this.processFiber(task); }
    ...
}
```

`processFiber` проверяет `fiber.counter === 0` и вызывает `fiber.complete()`.

### 5.3. Порядок фаз в `RootFiber.complete()` и `_destroy()`

Посмотрите на `RootFiber.complete()` (строки 1845–1887) — здесь зафиксирован точный порядок всех синхронных хуков:

1. `this.locked = true` — блокирует файбер на время патча (если кто-то мутирует state прямо в `onWillPatch`, `node.render()` на строке 2510 увидит `current.root.locked` и отложит новый рендер на следующий microtick).
2. **Step 1 — `onWillPatch`**: цикл `for (current of this.willPatch)` идёт **сверху вниз (top-down: родитель → дети)**, потому что родитель добавляет себя в `willPatch` раньше детей.
3. **Step 2 — `node._patch()`**: синхронно патчит весь Block DOM и вызывает `beforeRemove() → _destroy()` для удалённых дочерних компонентов.
4. `this.locked = false`.
5. **Step 4 — `onMounted`**: цикл `while ((current = mountedFibers.pop()))` идёт **снизу вверх (bottom-up: дети → родитель)**!
6. **Step 5 — `onPatched`**: цикл `while ((current = patchedFibers.pop()))` тоже идёт **снизу вверх (bottom-up: дети → родитель)**!

А при удалении компонента в `ComponentNode._destroy()` (строки 2571–2592):

- `willUnmount` вызывается **до** рекурсии по `this.children` → **сверху вниз (родитель → дети)**.
- `willDestroy` вызывается **после** рекурсии по `this.children` → **снизу вверх (дети → родитель)**.

### 5.4. Отмена файберов и `forceNextRender`

Если во время незавершённого рендера (например, пока ребёнок ждал `onWillUpdateProps`) сверху пришёл новый рендер, `makeRootFiber` вызывает `cancelFibers(current.children)` (строки 1742–1775):

- Детям в статусе `NEW` вызывается `node.cancel()` (попадают в `scheduler.cancelledNodes`).
- Смонтированным детям ставится **`node.forceNextRender = true`** (строки 1758 и 1769). Зачем? Потому что подписки этого ребёнка уже могли быть сброшены при уведомлении, а его отменённый fiber так и не дошёл до `_render()` — без `forceNextRender` новый рендер родителя с теми же props пропустил бы ребёнка и навсегда потерял бы его обновления!

---

## 6. Короткое резюме ключевых механик

- **4 `WeakMap` без утечек**: `targets`, `reactiveCache`, `targetToKeysToCallbacks`, `callbacksToTargets`. Повторный `reactive(proxy, cb2)` оборачивает **исходный raw-объект**, а не прокси поверх прокси.
- **Подписки ленивые и одноразовые (one-shot)**: `get` проксирует вложенные объекты по требованию; `notifyReactives` стирает все подписки колбэка до его вызова.
- **`useState` + `batched`**: один общий microtick-колбэк на узел + авто-подписка на реактивные пропсы в `ComponentNode` + зачистка в `willDestroy`.
- **Атомарность через `Fiber`**: `RootFiber.counter` не даёт патчить DOM, пока все async-хуки поддерева не завершатся; при `counter === 0` `Scheduler.flush()` планирует `requestAnimationFrame`.
- **Направление хуков в дереве**: `onWillPatch` и `onWillUnmount` — **сверху вниз** (и `unshift` внутри узла); `onMounted`, `onPatched` и `onWillDestroy` — **снизу вверх**. `onWillRender` / `onRendered` оборачивают `node.renderFn`.

---

## 7. Практическое задание (на локальном Odoo 19)

Откройте локальный Odoo 19 в браузере (любую форму, например `res.partner`) и выполните в DevTools Console (прямо используя `window.__OWL_DEVTOOLS__`, который OWL регистрирует на строке 5970!):

1. **Исследуйте живые подписки OWL-компонента**:
   - Достаньте приложение: `const [app] = __OWL_DEVTOOLS__.apps;`
   - Найдите в дереве `app.root` (через `Object.values(node.children)`) любой смонтированный компонент (например, `FormController` или `ActionContainer`).
   - Выведите его `node.subscriptions` (геттер на строке 2720 вызывает `getSubscriptions`!) — посмотрите, на какие именно raw-объекты и ключи он сейчас подписан.
2. **Проверьте one-shot и `batched()` вживую**:
   - Создайте мини-эксперимент в консоли с `__OWL_DEVTOOLS__.reactive`:
     - Сделайте объект `const raw = { a: 1, b: 2, nested: { x: 10 }, d: new Date() };`
     - Создайте прокси `let calls = 0; const r = __OWL_DEVTOOLS__.reactive(raw, () => console.log("notified", ++calls));`
     - Прочитайте `r.a` и `r.nested.x`, потом измените `r.a = 2`, а затем сразу `r.nested.x = 20` — убедитесь, что второй вызов **не** сработал (подписки сброшены после первого `notifyReactives`!).
     - Проверьте `r.d === raw.d` (`Date` не стал прокси) и `__OWL_DEVTOOLS__.toRaw(r.nested) === raw.nested`.
3. **Проверьте порядок хуков в тестовом компоненте** (или временно добавив мини-компонент `Parent` + `Child` в dev-модуле):
   - Зарегистрируйте в `Parent` и `Child` по 2 колбэка `onWillRender`, `onWillPatch`, `onMounted`, `onPatched`, `onWillUnmount`, `onWillDestroy` с `console.log`.
   - Убедитесь вживую: два `onWillRender` в одном компоненте идут в обратном порядке, `onWillPatch` — Parent→Child (и LIFO внутри), `onMounted`/`onPatched` — Child→Parent, `onWillUnmount` — Parent→Child, `onWillDestroy` — Child→Parent.

---

## 8. Вопросы на проверку (уровень эксперта)

1. **Двойной `reactive()` и общий стор сервиса.** Сервис в Odoo 19 создаёт общий объект `const store = reactive({ count: 0, filter: "all" })` (без колбэка), а два разных компонента делают `this.store = useState(store)`. Компонент A читает только `count`, компонент B — только `filter`. Опишите по шагам (со ссылкой на 4 `WeakMap` и строки 2152–2169), почему запись `this.store.count++` в компоненте A не вызовет рендер компонента B, и что окажется внутри raw-объекта, если записать `this.store.sub = someOtherProxy`.
2. **Почему подписка исчезает при деструктуризации и в `t-if`.** Разработчик написал в `setup()`: `const { user } = this.state;` и использует локальную переменную или геттер, который не трогает `this.state.user`. Почему после первого же изменения любого другого поля `this.state` компонент перестанет реагировать на изменения, даже если `user` был реактивным? (Опирайтесь на `notifyReactives` и `clearReactivesForCallback`, строки 2060–2099.)
3. **Зачем в `ComponentNode.render()` нужен второй `await Promise.resolve()` (строка 2533), если `useState` уже обёрнут в `batched()` (строка 268)?** Разберите сценарий, когда в одном обработчике события изменился общий реактивный стор, на который подписаны и родитель, и ребёнок. Что бы произошло без этого второго микротика и проверки `!fiber.parent` на строке 2548?
4. **Атомарность `Fiber` и ловушка отмены (`cancelFibers`).** Допустим, родитель запустил рендер, ребёнок A ушёл в долгий `await` внутри `onWillUpdateProps`, а в это время у ребёнка A сработал локальный `useState`, после чего родитель снова перерендерился с теми же props для A. Как `RootFiber.counter`, `ComponentNode.render()` (строки 2516–2521) и `cancelFibers()` (строки 1751–1771, `forceNextRender`) совместно гарантируют, что локальное изменение ребёнка A не потеряется?
5. **Сюрпризы хуков жизненного цикла.** Объясните с опорой на исходники (`owl.js:1851–1886, 2571–2592, 2788–2828`):
   - Почему в одном компоненте два вызова `onWillPatch` или `onWillUnmount` выполняются в обратном порядке, а два `onMounted` — в прямом?
   - Почему `onWillRender` ведёт себя как LIFO, хотя у него даже нет массива на `ComponentNode`?
   - Что произойдёт, если мутировать `this.state` прямо внутри `onWillPatch` (см. `this.locked` на строках 1847 и 2510)?

::: tip
Отвечайте своими словами и ссылайтесь на функции и строки из урока. Следующий урок — registry веб-клиента и система сервисов в Odoo 19 (`registry`, `startServices`, `useService`, `orm` service).
:::

---
title: patch() и наследование OWL-компонентов — WeakMap, цепочка super, unpatch
slug: owl-patch-component-inheritance
direction: odoo-technical
module: frontend
order: 30
level: advanced
kind: lesson
est_minutes: 22
summary: 'Как работает patch() в Odoo 19: WeakMap патчей, цепочка skeleton и super, дескрипторы и unpatch в patch.js.'
outcomes:
- 'Разбор исходников: addons/web/static/src/core/utils/patch.js'
- Как patch() стыкуется с OWL Component и реальным кодом Odoo 19
- Практическая задача на локальном Odoo 19
- 'Хранилище метаданных: patchDescriptions и getPatchDescription (строки 9–26)'
prerequisites: []
tags:
- owl
- patch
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
**Модуль 8 · Урок 43** · \~20 минут чтения · модуль 8 «QWeb, ассеты, OWL, patch, сервисы». Весь код взят из `odoo/odoo`, ветка `19.0` (HEAD `ee4370ac` на 23.12.2026). Номера строк привязаны к этому коммиту.
:::

## Тема и зачем это в реальных проектах

В уроках 41 и 42 мы разобрали две модели наследования в XML и QWeb/OWL-шаблонах: **primary** (создаётся новый шаблон-копия, исходный не меняется) и **extension** (изменяется существующий шаблон на месте). В JavaScript-части OWL-компонентов в Odoo 19 действует ровно та же дилемма:

- `class MyFormRenderer extends FormRenderer` — это **primary**-наследование. Вы создаёте *новый* класс компонента, регистрируете его в `registry.category("views")` (или используете напрямую в своём шаблоне), а исходный `FormRenderer` во всех остальных экранах Odoo остаётся нетронутым.
- `patch(FormRenderer.prototype, { ... })` — это **extension**-наследование. Вы *мутируете существующий класс на месте*: любой экран, который рендерит `FormRenderer`, любой подкласс `FormRenderer` и даже уже созданные экземпляры (при следующем вызове метода) получают ваше изменение.

В реальных проектах с `patch()` регулярно возникают четыре класса багов:

1. **Патчат класс вместо прототипа** (`patch(FormController, { setup() { ... } })` вместо `patch(FormController.prototype, ...)`) — метод попадает в статические свойства конструктора и никогда не вызывается на экземпляре.
2. **Ломают `super`** — пишут `setup: function() { super.setup(); }` или стрелочную функцию, либо не понимают, как `super` вообще может работать внутри обычного объектного литерала `{ ... }`, переданного в `patch()`.
3. **Затирают геттер или сеттер** — переопределяют только `get value()`, не задумываясь, что происходит с `set value(v)` у родителя.
4. **Неправильно расширяют статические поля компонента** (`static props`, `static components`, `static template`) или мутируют общий объект `Base.components` в подклассе, случайно ломая базовый компонент.

К тому же в Odoo 17+ (и, соответственно, в 19.0) у `patch()` изменилась сигнатура: раньше вторым аргументом передавалось строковое имя патча `patch(Obj, "my_module.patch_name", { ... })`, теперь второй аргумент — сразу объект `extension`, а передача строки бросает явный `Error`.

---

## Разбор исходников: `addons/web/static/src/core/utils/patch.js`

Весь механизм патчинга в Odoo 19 занимает ровно 139 строк в одном файле `addons/web/static/src/core/utils/patch.js`. Разберём его построчно.

### 1. Хранилище метаданных: `patchDescriptions` и `getPatchDescription` (строки 9–26)

```javascript
/** @type {WeakMap<object, PatchDescription>} */
const patchDescriptions = new WeakMap();

function getPatchDescription(objToPatch) {
    if (!patchDescriptions.has(objToPatch)) {
        patchDescriptions.set(objToPatch, {
            originalProperties: new Map(),
            skeleton: Object.create(Object.getPrototypeOf(objToPatch)),
            extensions: new Set(),
        });
    }
    return patchDescriptions.get(objToPatch);
}
```

Здесь важны все четыре детали:

- **`WeakMap`**: ключом выступает сам пропатченный объект `objToPatch` (обычно `SomeClass.prototype`). Так как ссылка слабая, если объект или временный класс в юнит-тестах больше нигде не используется, сборщик мусора свободно его соберёт — `patch.js` не создаёт утечек памяти.
- **`originalProperties: new Map()`**: хранит исходный `PropertyDescriptor` каждого ключа *до самого первого* патча (или `undefined`, если такого собственного свойства на `objToPatch` изначально не было). Это «точка отката» для `unpatch()`.
- **`skeleton: Object.create(Object.getPrototypeOf(objToPatch))`**: создаётся пустой «теневой» объект, прототипом которого становится текущий прототип `objToPatch` (например, для `FormController.prototype` это `Component.prototype`). Именно на `skeleton` будут складываться старые версии перезаписанных методов, чтобы до них дотягивался `super`.
- **`extensions: new Set()`**: хранит все активные объекты-патчи в **строгом порядке применения** (JS `Set` гарантирует порядок вставки). Это критично для `unpatch()`, когда снимается патч из середины цепочки.

### 2. Копирование дескрипторов и сохранение старых свойств (строки 71–92)

```javascript
export function patch(objToPatch, extension) {
    if (typeof extension === "string") {
        throw new Error(
            `Patch "${extension}": Second argument is not the patch name anymore, it should be the object containing the patched properties`
        );
    }

    const description = getPatchDescription(objToPatch);
    description.extensions.add(extension);

    const properties = Object.getOwnPropertyDescriptors(extension);
    for (const [key, newProperty] of Object.entries(properties)) {
        const oldProperty = Object.getOwnPropertyDescriptor(objToPatch, key);
        if (oldProperty) {
            // Store the old property on the skeleton.
            Object.defineProperty(description.skeleton, key, oldProperty);
        }

        if (!description.originalProperties.has(key)) {
            // Keep a trace of original property (prop before first patch), useful for unpatching.
            description.originalProperties.set(key, oldProperty);
        }
```

Обратите внимание на две ключевые вещи:

1. Используется `Object.getOwnPropertyDescriptors(extension)`, а не `Object.entries(extension)` или `Object.assign`. Почему? Потому что `Object.assign` **вызывает геттеры** в момент копирования и превращает их в обычные data-свойства! А `getOwnPropertyDescriptors` переносит дескриптор целиком (`get`, `set`, `value`, `writable`, `enumerable`, `configurable`), не выполняя код геттера.
2. `oldProperty = Object.getOwnPropertyDescriptor(objToPatch, key)` берёт только **собственное** свойство `objToPatch`. Если метода `setup` не было прямо на `objToPatch`, а он лежал выше по цепочке (на `Component.prototype`), то `oldProperty` будет `undefined` — и это правильно: `description.skeleton` и так уже унаследован от `Object.getPrototypeOf(objToPatch)`, поэтому `super.setup()` сам поднимется туда по прототипной цепочке.

### 3. Две тонкие детали: `isClassPrototype` и парные `get`/`set` (строки 32–57, 94–112)

```javascript
function isClassPrototype(objToPatch) {
    return (
        Object.hasOwn(objToPatch, "constructor") && objToPatch.constructor?.prototype === objToPatch
    );
}

function findAncestorPropertyDescriptor(objToPatch, key) {
    let descriptor = null;
    let prototype = objToPatch;
    do {
        descriptor = Object.getOwnPropertyDescriptor(prototype, key);
        prototype = Object.getPrototypeOf(prototype);
    } while (!descriptor && prototype);
    return descriptor;
}
```

И их применение внутри цикла `patch()` (строки 94–112):

```javascript
        if (isClassPrototype(objToPatch)) {
            // A property is enumerable on POJO ({ prop: 1 }) but not on classes (class A {}).
            // Here, we only check if we patch a class prototype.
            newProperty.enumerable = false;
        }

        if ((newProperty.get && 1) ^ (newProperty.set && 1)) {
            // get and set are defined together. If they are both defined
            // in the previous descriptor but only one in the new descriptor
            // then the other will be undefined so we need to apply the
            // previous descriptor in the new one.
            const ancestorProperty = findAncestorPropertyDescriptor(objToPatch, key);
            newProperty.get = newProperty.get ?? ancestorProperty?.get;
            newProperty.set = newProperty.set ?? ancestorProperty?.set;
        }

        // Replace the old property by the new one.
        Object.defineProperty(objToPatch, key, newProperty);
    }
```

Разберём обе защиты:

- **`isClassPrototype` и `enumerable = false`**: в ES6 методы внутри `class A { foo() {} }` создаются с `enumerable: false`, а свойства в объектном литерале `{ foo() {} }` — с `enumerable: true`. Если не сбросить `enumerable` при патче `A.prototype`, пропатченные методы начнут неожиданно появляться в `for..in` по экземплярам класса. При патче обычного объекта (POJO) `isClassPrototype` вернёт `false` и свойство останется перечисляемым.
- **Побитовый XOR `(newProperty.get && 1) ^ (newProperty.set && 1)`**: срабатывает, когда в `extension` задан *ровно один* аксессор — либо только `get`, либо только `set`. В JS accessor-дескриптор задаётся парой `{ get, set }`: если у базового класса были и геттер, и сеттер, а вы пропатчили только `get dynamic() { return super.dynamic + "!"; }`, то без строк 100–108 `Object.defineProperty` записал бы `set: undefined` и сломал бы запись `instance.dynamic = "x"`! Поэтому `findAncestorPropertyDescriptor` поднимается вверх по цепочке прототипов (начиная с самого `objToPatch`) и подклеивает недостающую половинку.

### 4. Магия `super` — одна строка 116

```javascript
    // Sets the current skeleton as the extension's prototype to make
    // `super` keyword working and then set extension as the new skeleton.
    description.skeleton = Object.setPrototypeOf(extension, description.skeleton);
```

Это самая важная строка во всём файле. Почему `super.setup()` вообще работает внутри объектного литерала `extension`?

По спецификации ECMAScript, у функций, объявленных в **method shorthand syntax** внутри объектного литерала (`{ setup() { super.setup(); } }`), движок JS при создании записывает скрытый внутренний слот `[[HomeObject]]`, который навсегда указывает на сам объект `extension`.

Когда внутри `setup()` выполняется `super.setup()`, движок делает ровно два шага:

1. Берёт `Object.getPrototypeOf([[HomeObject]])` — то есть прототип объекта `extension`.
2. Ищет в нём свойство `"setup"` и вызывает найденную функцию с текущим `this` (экземпляром компонента!).

Теперь проследим, какую цепочку строит строка 116, когда на `Base.prototype` последовательно накладывают два патча `patch1` и `patch2`:

1. **До патчей**: на `Base.prototype` лежит `Base.setup`, его прототип — `Component.prototype`.
2. **Применяем `patch1`**:
   - `skeleton0` создаётся с прототипом `Component.prototype`.
   - `Base.setup` копируется на `skeleton0`.
   - `patch1.setup` записывается на `Base.prototype`.
   - Строка 116: прототипом `patch1` становится `skeleton0`, и новым `description.skeleton` становится сам `patch1`.
3. **Применяем `patch2`**:
   - `oldProperty` на `Base.prototype` — это уже `patch1.setup`. Оно копируется на `description.skeleton` (т.е. на `patch1`, где оно и так уже было).
   - `patch2.setup` записывается на `Base.prototype`.
   - Строка 116: прототипом `patch2` становится `patch1`, и новым `description.skeleton` становится `patch2`.

В итоге при вызове `instance.setup()` исполнение проходит цепочку:

```txt
Base.prototype.setup (=== patch2.setup, [[HomeObject]] = patch2)
  └─ super.setup() → proto(patch2) = patch1 → patch1.setup ([[HomeObject]] = patch1)
       └─ super.setup() → proto(patch1) = skeleton0 → Base.setup (оригинал)
            └─ super.setup() → proto(skeleton0) = Component.prototype → Component.setup
```

::: warning
**Почему нельзя писать `setup: function() { super.setup(); }` или стрелочную функцию?**  
  
У `function() {}` (обычное свойство-функция) нет слота `[[HomeObject]]`, поэтому `super` внутри неё — это `SyntaxError` ещё на этапе парсинга. У стрелочной функции `() => {}` нет ни своего `this`, ни `[[HomeObject]]`. В объекте `extension` для `patch()` методы с `super` должны быть написаны только в кратком синтаксисе `setup() { ... }` (или `get foo() { ... }` / `set foo(v) { ... }`).
:::

### 5. Как работает `unpatch()` (строки 118–137)

```javascript
    return () => {
        // Remove the description to start with a fresh base.
        patchDescriptions.delete(objToPatch);

        for (const [key, property] of description.originalProperties) {
            if (property) {
                // Restore the original property on the `objToPatch` object.
                Object.defineProperty(objToPatch, key, property);
            } else {
                // Or remove the property if it did not exist at first.
                delete objToPatch[key];
            }
        }

        // Re-apply the patches without the current one.
        description.extensions.delete(extension);
        for (const extension of description.extensions) {
            patch(objToPatch, extension);
        }
    };
}
```

Посмотрите на элегантность этого решения: вместо хрупкого «вырезания» одного узла из середины цепочки прототипов `skeleton` (где у одного патча могли быть свои уникальные ключи, а у другого — перекрывающиеся), `unpatch()`:

1. Удаляет запись из `patchDescriptions`.
2. Полностью откатывает `objToPatch` к исходному состоянию по `originalProperties` (восстанавливает старые дескрипторы и удаляет свойства, которых раньше не было).
3. Убирает свой `extension` из `description.extensions` и **заново прогоняет `patch(objToPatch, ext)`** для всех оставшихся патчей в их исходном порядке!

В тестах `addons/web/static/tests/core/utils/patch.test.js` (тест `"two patch/unpatch (unpatch 1 > 2)"`) явно проверяется, что снятие *первого* патча оставляет *второй* полностью рабочим с корректным `super`. А тест `"instance fields"` фиксирует важную границу: `unpatch()` **не откатывает** поля, уже записанные в `this` живых экземпляров во время `setup()`.

---

## Как `patch()` стыкуется с OWL `Component` и реальным кодом Odoo 19

Заглянем в `addons/web/static/lib/owl/owl.js` — класс `Component` и конструктор `ComponentNode` (строки 2443+):

```javascript
class Component {
    constructor(props, env, node) {
        this.props = props;
        this.env = env;
        this.__owl__ = node;
    }
    setup() { }
    render(deep = false) {
        this.__owl__.render(deep === true);
    }
}
Component.template = "";
```

И момент создания экземпляра внутри `ComponentNode`:

```javascript
this.component = new C(props, env, this);
const ctx = Object.assign(Object.create(this.component), { this: this.component });
this.renderFn = app.getTemplate(C.template).bind(this.component, ctx, this);
this.component.setup();
```

Отсюда следуют три фундаментальных правила OWL в Odoo 19:

1. **Почему вся инициализация в `setup()`, а не в `constructor()`?**  
Когда выполняется `new C(props, env, this)`, JS вызывает саму функцию-конструктор `C`, а **не** `C.prototype.constructor`. Пропатчить `constructor` через `patch(C.prototype, ...)` невозможно! А вот `this.component.setup()` вызывается как обычный метод на прототипе — и причём в момент, когда в `owl.js` уже выставлен глобальный `currentNode = this`. Поэтому внутри пропатченного `setup()` полноценно работают все OWL-хуки: `useState()`, `useService()`, `useSubEnv()`, `onMounted()`, `onWillUnmount()`.
2. **Как в Odoo 19 расширяют статические свойства компонента (`props`, `components`, `template`)?**  
В `addons/web/static/src/views/form/form_renderer.js` (строка 29) у компонента объявлены статические поля:
   ```javascript
   export class FormRenderer extends Component {
       static template = xml`<t t-call="{{ templates.FormRenderer }}" ... />`;
       static components = { Field, FormLabel, ButtonBox, ViewButton, Widget, Notebook, ... };
       static props = { archInfo: Object, Compiler: { type: Function, optional: true }, ... };
   ```

   А в `addons/mail/static/src/chatter/web/form_controller.js` (строки 9–26) модуль `mail` расширяет `FormController` сразу двумя способами — статические `props` на самом классе, а поведение экземпляра через `patch(FormController.prototype, ...)`:

   ```javascript
   FormController.props = {
       ...FormController.props,
       fullComposerBus: { type: EventBus, optional: true },
   };

   patch(FormController.prototype, {
       setup() {
           super.setup(...arguments);
           if (this.env.services["mail.store"]) {
               this.mailStore = useService("mail.store");
           }
           useSubEnv({
               chatter: {
                   fetchThreadData: true,
                   fetchMessages: true,
               },
           });
       },
   });
   ```

   А в `addons/mail/static/src/chatter/web/form_renderer.js` (строки 13–33) `mail` патчит `FormRenderer.prototype`, добавляя `this.mailComponents = { AttachmentView, Chatter }`, `useState`, `useService` и хуки `onMounted` / `onWillUnmount` прямо в `setup()`.
3. **Взаимодействие `extends` и `patch()` (порядок не важен)**  
В `patch.test.js` есть целая матрица тестов (`"extend > patch base > unpatch base"`, `"patch base > extend > unpatch base"` и т.д.). Если модуль A написал `class Sub extends Base {}`, а модуль B **позже** вызвал `patch(Base.prototype, { fn() { super.fn(); ... } })`, то `new Sub().fn()` всё равно выполнит `Base.fn → patch.fn → Sub.fn`! Почему? Потому что `Object.getPrototypeOf(Sub.prototype) === Base.prototype`, и `super.fn()` внутри `Sub` ищет свойство `fn` динамически на `Base.prototype`, где уже лежит пропатченная версия.

### Сравнение: `extends` vs `patch(Comp.prototype)` vs статический `patch`

| Что нужно сделать | Механизм | Влияет на исходный компонент? | Подводный камень |
| --- | --- | --- | --- |
| Новый вариант вью/виджета под новым именем в `registry` | `class MyComp extends BaseComp` | Нет (аналог `primary`) | Если в `MyComp` написать `MyComp.components.X = X` без копирования `{ ...BaseComp.components, X }`, вы мутируете `BaseComp.components`! |
| Изменить поведение существующего компонента везде в Odoo | `patch(BaseComp.prototype, { ... })` | Да (аналог `extension`), вкл. подклассы и живые экземпляры | Не забыть `.prototype`; методы с `super` писать только в shorthand-синтаксисе `setup() {}` |
| Добавить пропсы / дочерние компоненты в существующий класс | `BaseComp.props = { ...BaseComp.props, ... }` или `patch(BaseComp.components, { ... })` | Да | `validateProps` в `owl.js` (стр. 3235) читает `comp.constructor.components[name]` и `ComponentClass.props` при рендере |

---

## Краткое резюме ключевых механик

- `patch(objToPatch, extension)` хранит метаданные в `WeakMap` (`originalProperties`, `skeleton`, `extensions`) — без утечек памяти.
- Свойства копируются через `Object.getOwnPropertyDescriptors`, поэтому геттеры/сеттеры не вычисляются при патче, а переносятся как дескрипторы.
- На прототипе класса (`isClassPrototype`) новым свойствам принудительно выставляется `enumerable: false`, как у нативных методов ES6-классов.
- Если патч задаёт только `get` или только `set`, `findAncestorPropertyDescriptor` доклеивает вторую половинку из цепочки прототипов.
- Работа `super` держится на `[[HomeObject]]` (method shorthand) и строке `description.skeleton = Object.setPrototypeOf(extension, description.skeleton)`.
- `unpatch()` не режет цепочку вручную: он откатывает `objToPatch` к `originalProperties` и заново применяет оставшиеся `extensions` в исходном порядке.
- В OWL инициализацию всегда выносят в `setup()`, потому что `constructor` нельзя пропатчить через `Component.prototype`, а `setup()` вызывается как метод при активном `currentNode`.

---

## Практическая задача на локальном Odoo 19

Проделайте два коротких эксперимента на вашем локальном инстансе Odoo 19 (в DevTools → Console на открытой форме любого документа, например `res.partner`):

1. **Посмотрите живую цепочку `patch()` на реальном компоненте Odoo 19**:  
Откройте в браузере форму партнёра, затем в DevTools → Sources откройте `addons/web/static/src/core/utils/patch.js` и поставьте breakpoint на строке 116 (`description.skeleton = Object.setPrototypeOf(extension, description.skeleton)`) с условным брейкпоинтом:
   ```javascript
   objToPatch?.constructor?.name === "FormController"
   ```

   Перезагрузите страницу с открытым DevTools и посмотрите:

   - Сколько раз сработал брейкпоинт (какие модули пропатчили `FormController.prototype` в вашей базе)?
   - Что лежит в `description.extensions` и какова цепочка `Object.getPrototypeOf` у `description.skeleton`?
2. **Проверьте поведение `unpatch()` и парного `get/set` в Console**:  
Воспроизведите минимальный пример с двумя патчами и геттером/сеттером (можете скопировать логику из `patch.js` или импортировать `patch` в тестовом JS-файле вашего модуля):
   - Базовый класс `A` с `get val()` и `set val(v)`, а также методом `run()`.
   - Наложите `unpatch1 = patch(A.prototype, { run() { return super.run() + "+p1"; } })`.
   - Наложите `unpatch2 = patch(A.prototype, { run() { return super.run() + "+p2"; }, get val() { return super.val * 2; } })`.
   - Убедитесь, что `a.val = 10; a.val` возвращает `20` (сеттер не сломался!), а затем вызовите `unpatch1()` (именно первый!) и проверьте, что возвращает `a.run()` и чему равен `Object.getOwnPropertyDescriptor(A.prototype, "run").enumerable`.

---

## Экспертные вопросы

1. Зачем в `patch.js` нужен отдельный объект `skeleton`, если все свойства из `extension` всё равно копируются на `objToPatch` через `Object.defineProperty`? Что именно сломалось бы, если бы `skeleton` не было?
2. Почему внутри `patch(Comp.prototype, { ... })` запись `setup() { super.setup(); }` работает, а `setup: function() { super.setup(); }` и `setup: () => { super.setup(); }` — нет? Опишите на уровне `[[HomeObject]]` и прототипа `extension`.
3. Что произойдёт, если в базовом классе `Base` определены и `get x()`, и `set x(v)`, а ваш патч переопределяет только `get x()`, и при этом в `patch.js` убрать блок со строками 100–108 (проверка XOR и `findAncestorPropertyDescriptor`)?
4. Модуль A объявил `class CustomForm extends FormController {}`, а модуль B загрузился позже и вызвал `patch(FormController.prototype, { setup() { super.setup(); this.flag = true; } })`. Будет ли `this.flag === true` у экземпляра `new CustomForm(...)`? А если экземпляр `inst = new CustomForm(...)` был создан *до* вызова `patch()`, увидит ли он новый метод `foo()` из патча и увидит ли `this.flag`?
5. Представьте, что два модуля пропатчили один и тот же метод `Base.prototype.save` в порядке `patch1`, затем `patch2`. Потом в тесте вызвали `unpatch1()`. Что именно делает `patch.js` (строки 118–137), чтобы `super.save()` внутри `patch2` продолжил вызывать оригинальный `Base.prototype.save`, а не удалённый `patch1.save`?

::: tip
Отвечайте своими словами и ссылайтесь на функции и строки из урока. Следующий урок — реактивность и жизненный цикл OWL-компонента: `useState`, `Proxy`, `ComponentNode`, `Fiber` и батчинг рендера в `owl.js`.
:::

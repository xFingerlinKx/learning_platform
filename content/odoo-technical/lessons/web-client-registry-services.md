---
title: Registry веб-клиента и система сервисов в Odoo 19 — startServices, useService
slug: web-client-registry-services
direction: odoo-technical
module: frontend
order: 50
level: advanced
kind: lesson
est_minutes: 22
summary: 'Registry веб-клиента Odoo 19 и система сервисов: startServices, зависимости сервисов, useService и orm service.'
outcomes:
- 'Точка входа: от startWebClient до makeEnv и startServices'
- 'Registry: EventBus, sequence, кеширование и валидация только в debug'
- 'Запуск сервисов: startServices и топологические волны _startServices'
- 'useService и _protectMethod: как Odoo спасает компоненты от «умерших» RPC'
prerequisites: []
tags:
- owl
- registry
- services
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
**Модуль 8 · Урок 45** · \~20–25 минут чтения · модуль 8 «QWeb, ассеты, OWL, patch, сервисы». Весь код взят из `odoo/odoo`, ветка `19.0` (HEAD `eb50d9ce` на 25.12.2026), файлы `addons/web/static/src/start.js`, `addons/web/static/src/core/registry.js`, `addons/web/static/src/env.js`, `addons/web/static/src/core/utils/hooks.js`, `addons/web/static/src/core/orm_service.js`. Номера строк привязаны к этому коммиту.
:::

## 1. Зачем разбираться в Registry и системе сервисов на уровне исходников

В Odoo 19 почти любая расширяемость веб-клиента устроена через две связки: **реестр** (`registry`) и **сервисы** (`env.services` + `useService`). Когда вы регистрируете новый виджет поля, действие, элемент systray, горячую клавишу или собственный сервис — вы делаете `registry.category(...).add(...)`. Когда компонент вызывает `this.orm.searchRead(...)`, `this.action.doAction(...)` или `this.notification.add(...)` — он работает с объектом, который собрала связка `startServices(env)` + `useService(name)`.

На практике без понимания этих \~500 строк исходников регулярно возникают загадочные баги:

- модуль добавил сервис в реестр позже другого модуля — почему порядок импортов не сломал зависимости, а вот циклическая зависимость уронила загрузку веб-клиента с пустым списком `Missing dependencies`;
- схема валидации реестра молча пропустила кривой объект на проде, но упала на локальной машине;
- компонент закрылся во время RPC-запроса, а код после `await this.orm.read(...)` «просто исчез» без ошибки — зато при ошибке сервера `catch` всё-таки сработал;
- `this.orm.silent.cache().read(...)` не испортил глобальный `orm`-сервис, но сохранил защиту от unmount.

Разберём всю цепочку от запуска веб-клиента до вызова `/web/dataset/call_kw` по реальному коду Odoo 19.

---

## 2. Точка входа: от startWebClient до makeEnv и startServices

Загрузка веб-клиента начинается в `addons/web/static/src/start.js:26–43`:

```javascript
// addons/web/static/src/start.js:26-43
export async function startWebClient(Webclient) {
    odoo.info = {
        db: session.db,
        server_version: session.server_version,
        server_version_info: session.server_version_info,
        isEnterprise: session.server_version_info.slice(-1)[0] === "e",
    };
    odoo.isReady = false;

    if (window.isSecureContext && session.browser_cache_secret) {
        rpc.setCache(new RPCCache("rpc", session.registry_hash, session.browser_cache_secret));
    }

    await whenReady();
    const app = await mountComponent(Webclient, document.body, { name: "Odoo Web Client" });
    const { env } = app;
    Component.env = env;
```

Самое интересное происходит внутри `mountComponent` и `makeEnv` в `addons/web/static/src/env.js`:

```javascript
// addons/web/static/src/env.js:31-45
export function makeEnv() {
    const bus = new EventBus();
    const prom = new Promise((resolve) => {
        bus.addEventListener("SERVICES-LOADED", resolve, { once: true });
    });
    return {
        bus,
        isReady: prom,
        services: {},
        debug: odoo.debug,
        get isSmall() {
            throw new Error("UI service not initialized!");
        },
    };
}
```

```javascript
// addons/web/static/src/env.js:230-254
export async function mountComponent(component, target, appConfig = {}) {
    let { env } = appConfig;
    const isRoot = !env;
    if (isRoot) {
        env = await makeEnv();
        await startServices(env);
    }
    const app = new App(component, {
        env,
        getTemplate,
        dev: env.debug || session.test_mode,
        warnIfNoStaticProps: !session.test_mode,
        name: component.constructor.name,
        translatableAttributes: ["data-tooltip"],
        translateFn: appTranslateFn,
        customDirectives,
        globalValues,
        ...appConfig,
    });
    const root = await app.mount(target);
    if (isRoot) {
        odoo.__WOWL_DEBUG__ = { root };
    }
    return app;
}
```

Что здесь важно отметить:

1. `env` создаётся **до** монтирования корневого OWL-приложения, и `await startServices(env)` полностью отрабатывает до `new App(...)`. Поэтому к моменту первого `setup()` любого компонента базовые сервисы уже лежат в `env.services`.
2. Геттер `isSmall` на старте намеренно кидает `Error("UI service not initialized!")` — позже `ui`-сервис переопределяет это свойство на `env`. Это защита от раннего обращения к размеру экрана до инициализации UI.
3. `env.isReady` — обычный `Promise`, который резолвится однократно по событию `"SERVICES-LOADED"` на `env.bus`.
4. Только корневой вызов (`!appConfig.env`) запускает сервисы и записывает `odoo.__WOWL_DEBUG__ = { root }` — именно через него мы будем инспектировать сервисы в DevTools.

---

## 3. Registry: EventBus, sequence, кеширование и валидация только в debug

Файл `addons/web/static/src/core/registry.js` (всего 210 строк) задаёт единый синглтон `export const registry = new Registry();` (строка 209). Посмотрим на класс целиком по ключевым методам:

```javascript
// addons/web/static/src/core/registry.js:14-23
const validateSchema = (name, key, value, schema) => {
    if (!odoo.debug) {
        return;
    }
    try {
        validate(value, schema);
    } catch (error) {
        throw new Error(`Validation error for key "${key}" in registry "${name}": ${error}`);
    }
};
```

```javascript
// addons/web/static/src/core/registry.js:64-132
export class Registry extends EventBus {
    constructor(name) {
        super();
        this.content = {};
        this.subRegistries = {};
        this.elements = null;
        this.entries = null;
        this.name = name;
        this.validationSchema = null;

        this.addEventListener("UPDATE", () => {
            this.elements = null;
            this.entries = null;
        });
    }

    add(key, value, { force, sequence } = {}) {
        if (this.validationSchema) {
            validateSchema(this.name, key, value, this.validationSchema);
        }
        if (!force && key in this.content) {
            throw new DuplicatedKeyError(
                `Cannot add key "${key}" in the "${this.name}" registry: it already exists`
            );
        }
        let previousSequence;
        if (force) {
            const elem = this.content[key];
            previousSequence = elem && elem[0];
        }
        sequence = sequence === undefined ? previousSequence || 50 : sequence;
        this.content[key] = [sequence, value];
        const payload = { operation: "add", key, value };
        this.trigger("UPDATE", payload);
        return this;
    }

    get(key, defaultValue) {
        if (arguments.length < 2 && !(key in this.content)) {
            throw new KeyNotFoundError(`Cannot find key "${key}" in the "${this.name}" registry`);
        }
        const info = this.content[key];
        return info ? info[1] : defaultValue;
    }
```

И методы чтения списка + подреестров (`registry.js:150-205`):

```javascript
// addons/web/static/src/core/registry.js:150-205
    getAll() {
        if (!this.elements) {
            const content = Object.values(this.content).sort((el1, el2) => el1[0] - el2[0]);
            this.elements = content.map((elem) => elem[1]);
        }
        return this.elements.slice();
    }

    getEntries() {
        if (!this.entries) {
            const entries = Object.entries(this.content).sort((el1, el2) => el1[1][0] - el2[1][0]);
            this.entries = entries.map(([str, elem]) => [str, elem[1]]);
        }
        return this.entries.slice();
    }

    remove(key) {
        const value = this.content[key];
        delete this.content[key];
        const payload = { operation: "delete", key, value };
        this.trigger("UPDATE", payload);
    }

    category(subcategory) {
        if (!(subcategory in this.subRegistries)) {
            this.subRegistries[subcategory] = new Registry(subcategory);
        }
        return this.subRegistries[subcategory];
    }

    addValidation(schema) {
        if (this.validationSchema) {
            throw new Error("Validation schema already set on this registry");
        }
        this.validationSchema = schema;
        for (const [key, value] of this.getEntries()) {
            validateSchema(this.name, key, value, schema);
        }
    }
```

Разберём тонкие детали этой реализации:

- **Наследование от OWL `EventBus`.** Сам `Registry` подписывается на собственное событие `"UPDATE"` в конструкторе, чтобы сбрасывать кеши `this.elements` и `this.entries`. На это же событие подписываются внешние потребители — например, `startServices` (для динамически догруженных сервисов) и компоненты вроде `MainComponentsContainer`.
- **Формат хранения и сортировка.** В `this.content[key]` лежит кортеж `[sequence, value]`. Дефолтный `sequence = 50`. При `getAll()` / `getEntries()` массив сортируется один раз и кешируется; наружу всегда отдаётся поверхностная копия `.slice()`, чтобы вызывающий код не мутировал внутренний кеш.
- **Скрытый нюанс `force: true` (строка 113).** Запись `sequence === undefined ? previousSequence || 50 : sequence` использует логическое ИЛИ (`||`), а не `??`. Если перезаписать с `{ force: true }` элемент, у которого был `sequence: 0`, не передавая новый `sequence`, его позиция незаметно станет `50`!
- **Разница между `get("k")` и `get("k", undefined)` (строка 127).** Проверка идёт по `arguments.length < 2`. Без второго аргумента отсутствие ключа бросает `KeyNotFoundError`; с любым вторым аргументом (даже `undefined`) вернётся `defaultValue`.
- **Валидация схемы работает только при `odoo.debug` (строка 15).** `addValidation(schema)` сразу проверяет и уже добавленные записи, и будущие — используя `validate` из `@odoo/owl`. Но если `!odoo.debug`, `validateSchema` делает ранний `return`. Поэтому невалидная структура сервиса упадёт в `?debug=1` и в тестах, но на проде без debug-режима не остановится на этапе `add()` (и упадёт позже с менее понятной ошибкой).
- **Дерево подреестров.** `registry.category("services")` лениво создаёт новый `new Registry("services")` в `this.subRegistries`. Категории можно вкладывать цепочкой: `registry.category("a").category("b")`.

---

## 4. Запуск сервисов: startServices и топологические волны \_startServices

Реестр сервисов объявляется и валидируется в `addons/web/static/src/env.js:51–58`:

```javascript
// addons/web/static/src/env.js:51-58
const serviceRegistry = registry.category("services");

serviceRegistry.addValidation({
    start: Function,
    dependencies: { type: Array, element: String, optional: true },
    async: { type: [{ type: Array, element: String }, { value: true }], optional: true },
    "*": true,
});
```

У дескриптора сервиса обязательно есть функция `start(env, dependencies)`, опционально — массив строк `dependencies` и поле `async` (либо `true`, если сам сервис — функция, либо массив имён асинхронных методов объекта-сервиса). `"*": true` разрешает произвольные дополнительные поля (например, `cleanup` или вспомогательные константы).

Теперь посмотрим, как работает сам загрузчик (`addons/web/static/src/env.js:60–171`):

```javascript
// addons/web/static/src/env.js:60-96
let startServicesPromise = null;

export async function startServices(env) {
    // Wait for all synchronous code so that if new services that depend on
    // one another are added to the registry, they're all present before we
    // start them regardless of the order they're added to the registry.
    await Promise.resolve();

    const toStart = new Map();
    serviceRegistry.addEventListener("UPDATE", async (ev) => {
        await Promise.resolve();
        const { operation, key: name, value: service } = ev.detail;
        if (operation === "delete") {
            return;
        }
        if (toStart.size) {
            const namedService = Object.assign(Object.create(service), { name });
            toStart.set(name, namedService);
        } else {
            await _startServices(env, toStart);
        }
    });
    await _startServices(env, toStart);
}
```

И ядро — функция `_startServices` (`env.js:98–171`):

```javascript
// addons/web/static/src/env.js:98-171
async function _startServices(env, toStart) {
    if (startServicesPromise) {
        return startServicesPromise.then(() => _startServices(env, toStart));
    }
    const services = env.services;
    for (const [name, service] of serviceRegistry.getEntries()) {
        if (!(name in services)) {
            const namedService = Object.assign(Object.create(service), { name });
            toStart.set(name, namedService);
        }
    }

    // start as many services in parallel as possible
    async function start() {
        let service = null;
        const proms = [];
        while ((service = findNext())) {
            const name = service.name;
            toStart.delete(name);
            const entries = (service.dependencies || []).map((dep) => [dep, services[dep]]);
            const dependencies = Object.fromEntries(entries);
            if (name in services) {
                continue;
            }
            const value = service.start(env, dependencies);
            if ("async" in service) {
                SERVICES_METADATA[name] = service.async;
            }
            proms.push(
                Promise.resolve(value).then((val) => {
                    services[name] = val || null;
                })
            );
        }
        await Promise.all(proms);
        if (proms.length) {
            return start();
        }
    }
    startServicesPromise = start().finally(() => {
        startServicesPromise = null;
    });
    await startServicesPromise;
    env.bus.trigger("SERVICES-LOADED");
    if (toStart.size) {
        const missingDeps = new Set();
        for (const service of toStart.values()) {
            for (const dependency of service.dependencies) {
                if (!(dependency in services) && !toStart.has(dependency)) {
                    missingDeps.add(dependency);
                }
            }
        }
        const depNames = [...missingDeps].join(", ");
        throw new Error(
            `Some services could not be started: ${[
                ...toStart.keys(),
            ]}. Missing dependencies: ${depNames}`
        );
    }

    function findNext() {
        for (const s of toStart.values()) {
            if (s.dependencies) {
                if (s.dependencies.every((d) => d in services)) {
                    return s;
                }
            } else {
                return s;
            }
        }
        return null;
    }
}
```

Построчный разбор ключевых механик:

1. **Зачем `await Promise.resolve()` в строках 73 и 80.** Это сброс в конец текущей очереди микрозадач (microtask queue). Пока синхронно выполняются все ES-модули бандла (или лениво подгруженный бандл), они успевают выполнить `serviceRegistry.add(...)`. Только после этого запускается `_startServices`, поэтому порядок загрузки файлов не ломает зависимости.
2. **Параллельный запуск волнами (топологическая сортировка).** В первой итерации `while ((service = findNext()))` выбираются все сервисы без зависимостей (волна 0), для каждого вызывается `service.start(env, dependencies)`, их результаты оборачиваются в `Promise.resolve(value)` и ждут друг друга через `await Promise.all(proms)`. Как только волна 0 записала свои значения в `services[name] = val || null`, `start()` рекурсивно запускает волну 1 — все сервисы, чьи зависимости теперь в `services`.
3. **Почему `services[name] = val || null` (строка 128).** Сервис может ничего не возвращать (side-effect сервис вроде `title` или `effect`). Запись `null` гарантирует, что ключ `name in services` станет `true`, и зависимые сервисы + `useService` увидят, что сервис стартовал.
4. **Динамические сервисы и сериализация.** Если новый сервис добавлен в `serviceRegistry` уже после старта (например, при ленивой подгрузке ассетов), сработает `UPDATE`-листенер. Если в этот момент уже идёт запуск (`startServicesPromise` не `null`), новый запуск встаёт в хвост промиса (`startServicesPromise.then(...)`). Удаление сервиса из реестра (`operation === "delete"`) намеренно игнорируется.
5. **`SERVICES_METADATA[name] = service.async` (строки 123–125).** Метаданные об асинхронных методах сохраняются в глобальный словарь из `hooks.js` прямо перед резолвом `start()`.
6. **Диагностика циклов и порядок событий (строки 141–157).** Обратите внимание на две детали:
   - `env.bus.trigger("SERVICES-LOADED")` вызывается **до** `if (toStart.size)`. То есть `env.isReady` резолвится даже если часть сервисов не смогла стартовать!
   - Если сервисы `A` и `B` зависят друг от друга (`A → B → A`), оба останутся в `toStart`, но для обоих `toStart.has(dependency)` будет `true`. Поэтому `missingDeps` окажется пустым, и ошибка будет выглядеть как: `Some services could not be started: A,B. Missing dependencies: ` — пустой хвост после двоеточия это классический признак цикла!

---

## 5. useService и \_protectMethod: как Odoo спасает компоненты от «умерших» RPC

Компоненты не должны напрямую брать `this.env.services.orm` — они вызывают хук `useService("orm")` в `setup()`. Смотрим `addons/web/static/src/core/utils/hooks.js:99–165`:

```javascript
// addons/web/static/src/core/utils/hooks.js:99-165
// In an object so that it can be patched in tests (prevent error on blocking RPCs after tests)
export const useServiceProtectMethodHandling = {
    fn() {
        return this.original();
    },
    mocked() {
        // Keep them unresolved so that no crash in test due to triggered RPCs by services
        return new Promise(() => {});
    },
    original() {
        return Promise.reject(new Error("Component is destroyed"));
    },
};

function _protectMethod(component, fn) {
    return function (...args) {
        if (status(component) === "destroyed") {
            return useServiceProtectMethodHandling.fn();
        }

        const prom = Promise.resolve(fn.call(this, ...args));
        const protectedProm = prom.then((result) =>
            status(component) === "destroyed" ? new Promise(() => {}) : result
        );
        return Object.assign(protectedProm, {
            abort: prom.abort,
            cancel: prom.cancel,
        });
    };
}

export const SERVICES_METADATA = {};

export function useService(serviceName) {
    const component = useComponent();
    const { services } = component.env;
    if (!(serviceName in services)) {
        throw new Error(`Service ${serviceName} is not available`);
    }
    const service = services[serviceName];
    if (SERVICES_METADATA[serviceName]) {
        if (service instanceof Function) {
            return _protectMethod(component, service);
        } else {
            const methods = SERVICES_METADATA[serviceName] ?? [];
            const result = Object.create(service);
            for (const method of methods) {
                result[method] = _protectMethod(component, service[method]);
            }
            return result;
        }
    }
    if (toRaw(service) !== service) {
        return useState(service);
    }
    return service;
}
```

Здесь собраны четыре архитектурных решения, о которых должен знать каждый senior Odoo-разработчик:

1. **Прототипная обёртка вместо копирования (строки 154–158).** Для каждого компонента `useService` создаёт легковесный объект `const result = Object.create(service)`, на котором переопределены только методы из `SERVICES_METADATA[serviceName]`. Всё остальное (геттеры, свойства, остальные методы) резолвится через прототип к оригинальному `service`.
2. **Два разных поведения `_protectMethod` при `status(component) === "destroyed"`:**
   - **Компонент уже уничтожен до вызова** (строка 118) → `Promise.reject(new Error("Component is destroyed"))` (в тестах `useServiceProtectMethodHandling.fn` патчат на `mocked()`, чтобы фоновые RPC после окончания теста не роняли раннер).
   - **Компонент уничтожился, пока RPC летел по сети** (строки 123–125) → возвращается **никогда не резолвящийся** `new Promise(() => {})`! Почему не `Promise.reject`? Потому что пользователь просто закрыл форму или перешёл на другой экран — это нормальный сценарий, а не ошибка. Вечный Promise аккуратно «останавливает» `async`-метод компонента прямо на точке `await`, не позволяя выполнить следующий код (например, запись в `this.state` или работу с `this.ref.el`, который уже `null`) и не порождая `UnhandledPromiseRejection`.
3. **Что `_protectMethod` НЕ глушит — две важные ловушки:**
   - `fn.call(this, ...args)` выполняется **до** `Promise.resolve(...)`. Значит, синхронное исключение внутри метода (например, `validateModel` в `orm.call`) вылетит синхронно.
   - У `prom.then(onFulfilled)` нет второго аргумента `onRejected`. Если компонент уже размонтирован, а сервер вернул ошибку (например, `AccessError` или сетевой сбой), `protectedProm` **зареджектится** и попадёт в ваш `catch` (если он есть)!
4. **Автоматический `useState` для реактивных сервисов (строки 161–163).** Если сервис вернул из `start()` объект, завёрнутый в OWL `reactive(...)`, то `toRaw(service) !== service` истинно, и `useService` сам вызывает `useState(service)` — компонент автоматически подписывается на изменения свойств сервиса (механику `reactive`/`useState` мы разбирали в уроке 44).
   - **Подвох:** ветка `if (SERVICES_METADATA[serviceName])` заканчивается `return result` на строке 158! То есть если у сервиса одновременно задан `async: [...]` и он возвращает `reactive(...)`, то `useState(service)` **не вызовется** — реактивность компонента на этот сервис работать не будет.

---

## 6. orm service изнутри: call\_kw, слияние контекста и прототипные модификаторы silent / cache

Посмотрим, как на базе всего вышесказанного устроен главный сервис веб-клиента — `addons/web/static/src/core/orm_service.js`:

```javascript
// addons/web/static/src/core/orm_service.js:98-173
export class ORM {
    constructor() {
        this.rpc = rpc; // to be overridable by the SampleORM
        /** @protected */
        this._silent = false;
        this._cache = false;
    }

    /** @returns {ORM} */
    get silent() {
        return Object.assign(Object.create(this), { _silent: true });
    }

    /**
     * @param {object} options
     * @returns {ORM}
     */
    cache(options = {}) {
        return Object.assign(Object.create(this), { _cache: options });
    }

    call(model, method, args = [], kwargs = {}) {
        validateModel(model);
        const url = `/web/dataset/call_kw/${model}/${method}`;
        const fullContext = Object.assign({}, user.context, kwargs.context || {});
        const fullKwargs = Object.assign({}, kwargs, { context: fullContext });
        const params = {
            model,
            method,
            args,
            kwargs: fullKwargs,
        };
        return this.rpc(url, params, {
            silent: this._silent,
            cache: this._cache,
        });
    }

    read(model, ids, fields, kwargs = {}) {
        validatePrimitiveList("ids", "number", ids);
        if (fields) {
            validatePrimitiveList("fields", "string", fields);
        }
        if (!ids.length) {
            return Promise.resolve([]);
        }
        return this.call(model, "read", [ids, fields], kwargs);
    }
```

И регистрация сервиса в самом конце файла (`orm_service.js:395–415`):

```javascript
// addons/web/static/src/core/orm_service.js:395-415
export const ormService = {
    async: [
        "call",
        "create",
        "nameGet",
        "read",
        "formattedReadGroup",
        "webReadGroup",
        "search",
        "searchRead",
        "unlink",
        "webResequence",
        "webSearchRead",
        "write",
    ],
    start() {
        return new ORM();
    },
};

registry.category("services").add("orm", ormService);
```

Обратите внимание на элегантность связки `useService("orm")` + `ORM`:

1. **Единая точка выхода `ORM.call`.** Все методы (`create`, `read`, `searchRead`, `webSearchRead`, `webSave`, `formattedReadGroup` и др.) валидируют аргументы на клиенте (`validateModel`, `validatePrimitiveList`, `validateObject`) и делегируют в `this.call(model, method, args, kwargs)`.
2. **Контекст всегда сливается с `user.context` (строка 129).** `Object.assign({}, user.context, kwargs.context || {})` гарантирует, что `lang`, `tz`, `uid`, `allowed_company_ids` уедут на сервер, даже если вы передали свой `kwargs.context` (при этом ваши ключи перекрывают одноимённые ключи из `user.context`).
3. **Почему `this.orm.silent` и `this.orm.cache(opts)` сделаны через `Object.create(this)`.**  
Когда компонент делает `this.orm = useService("orm")`, `this.orm` — это объект `result` (его прототип — общий `new ORM()`, а на самом `result` лежат обёртки `_protectMethod`).  
Когда вы пишете `this.orm.silent.cache().read(...)`:
   - `this.orm.silent` создаёт объект с прототипом `result` и собственным полем `_silent: true`;
   - `.cache()` создаёт ещё один объект с прототипом `silent`-объекта и собственным полем `_cache: {}`;
   - вызов `.read(...)` находит обёрнутый `_protectMethod` на прототипе `result`, вызывает `fn.call(this, ...)` с `this` = самый верхний объект цепочки, поэтому внутри `call()` `this._silent === true` и `this._cache` задан, **а общий экземпляр `ORM` остаётся нетронутым**, и защита от unmount работает!
4. **Почему `webSave`, `webRead`, `searchCount` нет в `ormService.async`, но они всё равно защищены.** Внутри `webSave` / `webRead` / `searchCount` последняя строка — `return this.call(...)`. Так как `this` — это `result` от `useService`, а `"call"` есть в `ormService.async`, обращение к `this.call(...)` проходит через `result.call` (обёрнутый в `_protectMethod`). А вот `read` специально внесён в `async`: при пустом `ids` он делает ранний `return Promise.resolve([])`, не доходя до `this.call` — и благодаря наличию `"read"` в `async` даже этот короткий возврат защищён на уничтоженном компоненте!

---

## 7. Короткая сводка ключевых механик

| Узел | Файл | Что делает и главный подвох |
| --- | --- | --- |
| `makeEnv` / `mountComponent` | `addons/web/static/src/env.js` | Создаёт `env`, запускает сервисы до `new App(...)`, кладёт root в `odoo.__WOWL_DEBUG__` |
| `Registry` | `addons/web/static/src/core/registry.js` | `EventBus`  • кортежи `[seq, val]`  • кеш `elements/entries`; `addValidation` работает только при `odoo.debug`; `force: true` с `seq=0` сбросит его в `50` |
| `startServices` / `_startServices` | `addons/web/static/src/env.js` | `await Promise.resolve()` → запуск волнами через `findNext()` и `Promise.all`; `SERVICES-LOADED` шлётся до проверки `toStart.size`; при цикле `Missing dependencies` пустой |
| `useService` / `_protectMethod` | `addons/web/static/src/core/utils/hooks.js` | `Object.create(service)`  • защита `async`-методов (вечный Promise при unmount в полёте); авто-`useState` только если нет `SERVICES_METADATA[name]` |
| `ORM` / `ormService` | `addons/web/static/src/core/orm_service.js` | `/web/dataset/call_kw/model/method`, merge `user.context`, цепочка прототипов для `silent` и `cache()` |

---

## 8. Практическое задание (на локальном Odoo 19)

Откройте любой экран веб-клиента Odoo 19 (например, контакты) с `?debug=1` и выполните в консоли Chrome DevTools три мини-эксперимента:

1. **Инспекция `env.services` и цепочки прототипов `useService("orm")`:**  
Получите корневой `env` через `const env = odoo.__WOWL_DEBUG__.root.env;`.
   - Выведите `Object.keys(env.services)` — посмотрите, сколько сервисов запущено и какие из них вернули `null` (`Object.entries(env.services).filter(([, v]) => v === null).map(([k]) => k)`).
   - Найдите любой смонтированный компонент, использующий `orm` (например, `FormController` или `ListController` в дереве `odoo.__WOWL_DEBUG__.root`) — у его `comp.orm` проверьте:
     - `comp.orm === env.services.orm` (должно быть `false`);
     - `Object.getPrototypeOf(comp.orm) === env.services.orm` (должно быть `true`);
     - `Object.keys(comp.orm)` — убедитесь, что собственные свойства `comp.orm` это ровно методы из `ormService.async`;
     - `const s = comp.orm.silent; Object.getPrototypeOf(s) === comp.orm` и `env.services.orm._silent` (остаётся `false`).
2. **Проверка защиты `_protectMethod` на живом и уничтоженном компоненте:**  
Сохраните ссылку на `comp.orm` текущего контроллера (`window._oldOrm = comp.orm`), затем перейдите в другое меню (чтобы прежний контроллер размонтировался). Выполните `window._oldOrm.searchCount("res.partner", [])` и зафиксируйте, какую именно ошибку вернёт промис.
3. **Проверка `kwargs.context` + Network-вкладка:**  
Выполните `await env.services.orm.searchRead("res.partner", [], ["name"], { limit: 1, context: { my_flag: 1 } })` и откройте запрос `/web/dataset/call_kw/res.partner/search_read` во вкладке Network → Payload. Убедитесь, что в `params.kwargs.context` одновременно присутствуют и ключи `user.context` (`lang`, `tz`, `uid`, `allowed_company_ids`), и ваш `my_flag: 1`.

---

## 9. Вопросы на проверку

1. В `startServices(env)` (`env.js:73`) и в обработчике `UPDATE` (`env.js:80`) первой строкой стоит `await Promise.resolve();`. Что сломалось бы в реальном приложении с несколькими модулями Odoo, если бы эту строку убрали?
2. В `_protectMethod` (`hooks.js:116-131`) при статусе `"destroyed"` до вызова возвращается `Promise.reject(new Error("Component is destroyed"))`, а если компонент уничтожился уже во время выполнения RPC — возвращается `new Promise(() => {})`. Объясните, зачем два разных поведения, и что произойдёт, если компонент размонтировался во время RPC, но сервер вернул `AccessError` (rejection), а в компоненте есть блок `try { await this.orm.read(...); } catch (e) { this.state.error = e; }`?
3. Вы пишете собственный сервис `cartService`: его `start()` возвращает `reactive({ items: [], add: async (id) => ... })`, и вы также указываете `async: ["add"]`, чтобы защитить асинхронный вызов `add` после unmount. Компонент делает `this.cart = useService("cart")` и рендерит `t-esc="cart.items.length"`. Будет ли компонент перерисовываться при изменении `cart.items`? Обоснуйте по строкам `hooks.js:142-165` и предложите правильный способ совместить реактивное состояние сервиса с асинхронными методами.
4. В кастомном модуле кто-то перезаписал элемент реестра через `reg.add("foo", newVal, { force: true })` (у исходной записи был `sequence: 0`), а в другом модуле два новых сервиса `svcA` и `svcB` случайно указали друг друга в `dependencies`. Опишите точно по коду `registry.js` и `env.js`, что произойдёт в обоих случаях (включая текст ошибки и состояние `env.isReady` во втором случае).

::: tip
Отвечайте своими словами и ссылайтесь на функции и строки из урока. Следующий урок — серверный QWeb и система ассетов/бандлов в Odoo 19 (`ir.qweb`, `ir.asset`, `AssetsBundle`).
:::

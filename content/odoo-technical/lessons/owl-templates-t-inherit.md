---
title: t-inherit и t-inherit-mode в OWL-шаблонах — generate_xml_bundle и templates.js
slug: owl-templates-t-inherit
direction: odoo-technical
module: frontend
order: 20
level: advanced
kind: lesson
est_minutes: 22
summary: 'Наследование OWL-шаблонов: t-inherit и t-inherit-mode, xml() и generate_xml_bundle, блоки templates и extensions, _getTemplate в templates.js.'
outcomes:
- 'Шаг 1. Сервер: AssetsBundle.xml() раскладывает шаблоны по блокам'
- 'Шаг 2. Сервер: generate_xml_bundle() превращает блоки в JS'
- 'Шаг 3. Клиент: реестр в @web/core/templates'
- 'Шаг 4. Клиент: _getTemplate — здесь наследование и применяется'
prerequisites: []
tags:
- owl
- templates
- t-inherit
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
**Модуль 8 · Урок 42** · \~20 минут чтения · модуль 8 «QWeb, ассеты, OWL, patch, сервисы». Весь код взят из `odoo/odoo`, ветка `19.0` (HEAD `f45e4004` на 22.12.2026). Номера строк относятся к этому коммиту.
:::

## Тема и зачем это в реальных проектах

В уроке 41 мы разобрали серверное наследование `ir.ui.view`: записи в БД, `_combine`, `apply_inheritance_specs`. У клиентских OWL-шаблонов (файлы `static/src/**/*.xml` в бандлах ассетов) ничего этого нет: ни записей в БД, ни `priority`, ни `active`. Наследование задаётся атрибутами `t-inherit` и `t-inherit-mode`, а применяет его JavaScript в браузере. Сервер только раскладывает шаблоны по «блокам» и генерирует JS-вызовы регистрации.

Где это встречается на практике:

1. **«Моя extension к `web.ListRenderer` не применилась к чужому primary-наследнику»**: порядок файлов в бандле и `blockId`.
2. **`Missing (primary) parent templates` / `Missing (extension) parent templates` в консоли**: родитель лежит в другом бандле или ещё не загружен.
3. **`Template X already exists`**: два файла объявили одно и то же `t-name`.
4. **`Element '...' cannot be located in element tree`**: клиентский аналог «cannot be located in parent view».
5. **«Invalid inherit mode»**: опечатка в `t-inherit-mode` ломает сборку XML *всего* бандла, а не одного шаблона.

---

## Шаг 1. Сервер: `AssetsBundle.xml()` раскладывает шаблоны по блокам

Файл `odoo/addons/base/models/assetsbundle.py`. XML-ассеты собираются в `self.templates` (`:100–101`: `elif extension == 'xml': self.templates.append(XMLAsset(...))`). Метод `xml()` (`:428`) начинается с docstring, и это его контракт:

```py
"""
Create a list of blocks. A block can have one of the two types "templates" or "extensions".
A template with no parent or template with t-inherit-mode="primary" goes in a block of type "templates".
A template with t-inherit-mode="extension" goes in a block of type "extensions".
"""
```

Основной цикл (`:455–475`):

```py
for template_tree in list(content_templates_tree):
    template_name = template_tree.get("t-name")
    inherit_from = template_tree.get("t-inherit")
    inherit_mode = None
    if inherit_from:
        inherit_mode = template_tree.get('t-inherit-mode', 'primary')
        if inherit_mode not in ['primary', 'extension']:
            addon = asset.url.split('/')[1]
            return asset.generate_error(self.env._(
                'Invalid inherit mode. Module "%(module)s" and template name "%(template_name)s"', ...))
    if inherit_mode == "extension":
        if block is None or block["type"] != "extensions":
            block = {"type": "extensions", "extensions": OrderedDict()}
            blocks.append(block)
        block["extensions"].setdefault(inherit_from, [])
        block["extensions"][inherit_from].append((template_tree, asset.url))
    elif template_name:
        if block is None or block["type"] != "templates":
            block = {"type": "templates", "templates": []}
            blocks.append(block)
        block["templates"].append((template_tree, asset.url, inherit_from))
    else:
        return asset.generate_error(self.env._("Template name is missing."))
```

Построчно:

- **Режим по умолчанию — `primary`**: `get('t-inherit-mode', 'primary')`. У серверных view всё наоборот: при наличии `inherit_id` по умолчанию ставится `extension` (урок 41, `_compute_defaults`). Если забыть `t-inherit-mode="extension"`, получится новый шаблон-клон, а не правка исходного.
- **Ошибка режима выходит из всего `xml()`** через `return`: остальные файлы уже не обрабатываются. Поэтому одна опечатка ломает XML-часть всего бандла. Что дальше делает `generate_error`, в этом уроке не разбирал.
- **Новый блок открывается при смене типа.** Подряд идущие extension-шаблоны попадают в один блок `extensions`. Первый же обычный или primary-шаблон открывает новый блок `templates`. Блоки чередуются в порядке файлов бандла, а этот порядок задают манифесты и зависимости модулей.
- **Extension не нужен `t-name`**: ключ блока — `inherit_from`. А шаблону без `t-inherit` или с primary-режимом `t-name` обязателен, иначе сработает ветка `else` с ошибкой «Template name is missing.».
- Парсер создаётся как `etree.XMLParser(ns_clean=True, recover=True, remove_comments=True)` (`:443`), поэтому комментарии из шаблонов в браузер не попадают.

## Шаг 2. Сервер: `generate_xml_bundle()` превращает блоки в JS

`generate_xml_bundle` (`:387–426`), ключевая часть:

```py
for block in blocks:
    if block["type"] == "templates":
        for (element, url, inherit_from) in block["templates"]:
            if inherit_from:
                primary_parents.add(inherit_from)
            name = element.get("t-name")
            names.add(name)
            template = get_template(element)
            content.append(f'registerTemplate("{name}", `{url}`, `{template}`);')
    else:
        for inherit_from, elements in block["extensions"].items():
            extension_parents.add(inherit_from)
            for (element, url) in elements:
                template = get_template(element)
                content.append(f'registerTemplateExtension("{inherit_from}", `{url}`, `{template}`);')

missing_names_for_primary = primary_parents - names
if missing_names_for_primary:
    content.append(f'checkPrimaryTemplateParents({json.dumps(list(missing_names_for_primary))});')
missing_names_for_extension = extension_parents - names
if missing_names_for_extension:
    content.append(f'console.error("Missing (extension) parent templates: {", ".join(missing_names_for_extension)}");')
```

- `get_template` (`:395–398`) ставит `xml:space="preserve"`, сериализует элемент и экранирует обратный слеш, обратную кавычку и `${`: шаблон попадает в JS template literal.
- **Важно:** наличие родителя проверяется **по именам этого бандла**. Для extension с родителем из другого бандла сервер добавит безусловный `console.error`. Для primary он добавит вызов `checkPrimaryTemplateParents`, а та уже в браузере проверяет имя по глобальному реестру `templates` (см. шаг 3). Получается, что для primary проверка мягкая, а для extension ошибка в консоли будет всегда. Это мой вывод из чтения кода, в документации я этого не видел.

Сгенерированный код оборачивается в модуль (`js()`, `:318–333`):

```py
odoo.define("{self.name}.bundle.xml", ["@web/core/templates"], function(require) {{
    "use strict";
    const {{ checkPrimaryTemplateParents, registerTemplate, registerTemplateExtension }} = require("@web/core/templates");
    /* {self.name} */
    {templates}
}});
```

Значит, шаблоны едут **внутри JS-бандла** (и в его закэшированном `ir.attachment`), отдельного XML-запроса нет.

## Шаг 3. Клиент: реестр в `@web/core/templates`

Файл `addons/web/static/src/core/templates.js`. Состояние модуля (`:107–124`):

- `templates`: имя → строка шаблона;
- `info`: имя → `{blockId, url}`;
- `templateExtensions`: родитель → blockId → список расширений;
- кэши `parsedTemplates` и `processedTemplates`;
- `let blockType = null; let blockId = 0;`.

`registerTemplate` (`:156–180`):

```javascript
const key = getKey(arguments);
if (registered.has(key)) {
    return;
}
registered.add(key);
if (blockType !== "templates") {
    blockType = "templates";
    blockId++;
}
if (name in templates && (info[name].url !== url || templates[name] !== templateString)) {
    throw new Error(`Template ${name} already exists`);
}
templates[name] = templateString;
info[name] = { blockId, url };
```

- **Идемпотентность:** ключ — это `JSON.stringify` всех аргументов, поэтому повторная загрузка того же бандла ничего не меняет.
- **Счётчик `blockId` глобальный** и общий для всех загруженных бандлов. Он увеличивается при каждой смене типа вызова, так же как на сервере открываются новые блоки. Получается сквозная шкала порядка регистрации.
- Конфликт имён: то же имя с *другим* url или *другим* содержимым даёт `Template ... already exists`.

`registerTemplateExtension` (`:187–217`) кладёт расширение в `templateExtensions[inheritFrom][blockId]` и переключает `blockType` так же. Обе функции возвращают функцию отмены регистрации. Похоже, она нужна для тестов, но где именно её вызывают, я не проверял.

## Шаг 4. Клиент: `_getTemplate` — здесь наследование и применяется

`getTemplate(name)` (`:143–149`) кэширует в `processedTemplates` результат `_getTemplate(name)`. Вся логика находится в `_getTemplate(name, blockId = null)` (`:38–105`).

**4.1. Primary-наследование** (`:53–73`):

```javascript
const inheritFrom = processedTemplate.getAttribute("t-inherit");
if (inheritFrom) {
    const parentTemplate = _getTemplate(inheritFrom, blockId || info[name].blockId);
    if (!parentTemplate) {
        throw new Error(
            `Constructing template ${name}: template parent ${inheritFrom} not found`
        );
    }
    const element = getClone(processedTemplate);
    processedTemplate = applyInheritance(getClone(parentTemplate), element, info[name].url);
    ...
    for (const { name, value } of element.attributes) {
        if (!["t-inherit", "t-inherit-mode"].includes(name)) {
            processedTemplate.setAttribute(name, value);
        }
    }
}
```

- Родитель собирается рекурсивно, но **с ограничением по `blockId`**: передаётся `info[name].blockId`, то есть блок, где зарегистрирован сам primary-наследник.
- Затем к *клону* родителя применяются операции наследника (`applyInheritance`). Атрибуты корня наследника переносятся на результат, кроме `t-inherit` и `t-inherit-mode`; так переносится и его `t-name`.
- Если у результата изменился тег корня (`:63–67`), создаётся элемент с тегом наследника, и в него переносятся дочерние узлы.

**4.2. Extension-наследование** (`:75–102`):

```javascript
for (const otherBlockId of Object.keys(templateExtensions[name] || {})) {
    if (blockId && otherBlockId > blockId) {
        break;
    }
    ...
    for (const { template, url } of parsedTemplateExtensions[name][otherBlockId]) {
        if (!urlFilters.every((filter) => filter(url))) {
            continue;
        }
        if (!inheritFrom && !cloned) {
            cloned = true;
            processedTemplate = getClone(processedTemplate);
        }
        processedTemplate = applyInheritance(processedTemplate, getClone(template), url);
    }
}
```

Это ключевое место урока:

- Extension применяются **по возрастанию `blockId`**. `templateExtensions[name]` — разреженный массив, и `Object.keys` отдаёт его индексы по возрастанию. Внутри одного блока действует порядок регистрации.
- **Отсечка `otherBlockId > blockId`**: когда родитель собирается *для primary-наследника*, к нему применяются только extension, зарегистрированные **не позже** блока наследника. Если шаблон запрошен напрямую через `getTemplate`, то `blockId === null` и применяются все extension.
- На практике primary-клон «замораживает» родителя на момент своего появления в бандле. Extension к `web.Foo` из модуля, загруженного позже, попадёт в сам `web.Foo`, но **не** в объявленный раньше `my.FooClone`. Это и объясняет кейс №1 из начала урока. Важен именно порядок *регистрации*, потому что blockId сквозной.
- `urlFilters` (`setUrlFilters`, `:229–235`) позволяют отключать расширения по url. Где это используется (видимо, в тестах), я не проверял.
- В `otherBlockId > blockId` строка (ключ объекта) сравнивается с числом. JS приводит строку к числу, так что сравнение получается числовым.

## Шаг 5. Клиент: `applyInheritance` и поддерживаемые позиции

Файл `addons/web/static/src/core/template_inheritance.js`, функция `applyInheritance(root, operations, url)` (`:325`):

```javascript
for (const operation of operations.children) {
    const target = getElement(root, operation);
    const position = operation.getAttribute("position") || "inside";
    ...
    switch (position) {
        case "replace": { root = replace(root, target, operation); break; }
        case "attributes": { modifyAttributes(target, operation); break; }
        case "inside": { ... }
        case "after": { ... }
        case "before": { addBefore(target, operation); break; }
        default:
            throw new Error(`Invalid position attribute: '${position}'`);
    }
}
```

- **`getNode`** (`:139–158`): для `<xpath>` вызывается `doc.evaluate(..., FIRST_ORDERED_NODE_TYPE)` и берётся **первый** узел, как в серверном `locate_node`. Для остальных тегов перебирается `root.querySelectorAll(tagName)` и берётся первый элемент, у которого совпали все атрибуты, кроме `position`.
- **`getElement`** (`:166–175`): если узел не найден, бросается `Element '...' cannot be located in element tree`.
- **`hasclass(...)`** в браузерном XPath 1.0 нет. `getXpath` (`:111–130`) переписывает его в `contains(concat(' ', @class, ' '), ' x ')`, а в debug-режиме предупреждает об использовании `contains(@class...)`.
- **`move`** в `switch` нет. Его обрабатывает `getNodes` (`:182–196`): вложенный `<xpath position="move">` *внутри* другой операции вырезает найденный узел и вставляет его на новое место.
- В debug-режиме (`odoo.debug && url`) в результат добавляются комментарии `From file: ...`. По ним удобно смотреть, откуда пришла правка.

::: warning
Что я в этом уроке **не** проверял по коду: как серверный `ir.qweb` обрабатывает `t-inherit` в шаблонах из `ir.ui.view` (по уроку 41, там наследование идёт через `inherit_id`), и когда реальный клиент вызывает `clearProcessedTemplates()`. Не считайте это фактами из урока.
:::

---

## Краткое резюме механик

- Сервер (`AssetsBundle.xml`) делит XML-ассеты на чередующиеся блоки `templates` и `extensions` в порядке файлов бандла. По умолчанию `t-inherit-mode` = **primary**.
- `generate_xml_bundle` генерирует вызовы `registerTemplate` / `registerTemplateExtension` внутри `odoo.define("<bundle>.bundle.xml", ...)` и проверки на отсутствующих родителей.
- Клиент ведёт глобальный `blockId`. Primary-наследник видит родителя только с extension из блоков ≤ своего. При прямом запросе шаблон получает все extension.
- `applyInheritance` берёт первый найденный узел. Позиции: `inside` (по умолчанию), `before`, `after`, `replace`, `attributes`; `move` — через вложенный xpath.
- Ошибки на сервере (ломают сборку): `Invalid inherit mode`, `Template name is missing.`. Ошибки на клиенте: `Template X already exists`, `template parent X not found`, `cannot be located in element tree`.

## Практика (локальный Odoo 19)

Создайте модуль `lesson42_tinherit` с зависимостью от `web`. Подключите в `web.assets_backend` три файла в таком порядке: `a.xml`, `b.xml`, `c.xml`.

1. `a.xml`: шаблон `<t t-name="lesson42.Base"><div class="o_l42"><span>base</span></div></t>` и primary-клон `lesson42.Clone` (`t-inherit="lesson42.Base"`, без `t-inherit-mode`), который добавляет `<span>clone</span>` внутрь `div`.
2. `b.xml`: extension к `lesson42.Base` (`t-inherit-mode="extension"`), которая добавляет `<span>ext-b</span>`.
3. `c.xml`: primary-клон `lesson42.Clone2` от `lesson42.Base`.
4. В консоли браузера (`?debug=assets`) выполните `const { getTemplate } = odoo.loader.modules.get("@web/core/templates");` и выведите `outerHTML` всех трёх шаблонов. Сначала предскажите, в каком из клонов появится `ext-b`, потом сверьтесь с выводом.
5. Замените в `b.xml` значение на `t-inherit-mode="Extension"` (с большой буквы) и опишите, что произошло с бандлом и консолью.

Если `odoo.loader.modules` у вас называется иначе, найдите другой способ получить модуль и напишите, как это сделали.

## Вопросы

1. Почему `Clone` и `Clone2` из практики получаются разными, хотя оба — primary-наследники одного родителя? Назовите строки `_getTemplate`, которые за это отвечают. Как изменится результат, если `b.xml` перенести в модуль, который загружается *раньше* `lesson42_tinherit`?
2. Сравните значение `mode` по умолчанию у `ir.ui.view` (урок 41) и `t-inherit-mode` в ассетах. Какую типичную ошибку порождает эта разница и как её распознать по результату?
3. Родитель шаблона лежит в `web.assets_backend`, а наследник — в другом бандле, который загружается лениво. Что сгенерирует `generate_xml_bundle` для primary- и для extension-наследника? Какая из проверок на самом деле учитывает шаблоны, уже загруженные в браузер?
4. Чем `getNode` в JS отличается от серверного `locate_node` для операции, заданной не через `xpath` (например, `<div class="a" position="after"/>`)? Почему такие селекторы хрупкие?
5. Почему `registerTemplate` не бросает ошибку при повторной регистрации с тем же url и тем же содержимым, но бросает при другом? Какой сценарий загрузки ассетов это поддерживает?

::: tip
Отвечайте своими словами и ссылайтесь на функции и строки из урока. Следующий урок — `patch()` и наследование OWL-компонентов: как `@web/core/utils/patch` подменяет методы и чем это отличается от наследования шаблонов.
:::

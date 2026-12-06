## ParamHelper 0.0 alpha

Interactive / auto CLI parameter collector. 

Describe params in JSON (name, short, prompt, type `string|number|boolean`, regexp, default,
`on_auto_missing`, `on_auto_invalid`), then call `run()`. 

In interactive mode it prompts sequentially, offering the CLI-provided or default value as the
default (ENTER accepts it; empty with no default skips the param). 

In auto mode (`--auto`, or `auto_mode=True/False` in the constructor to override it)
behavior is driven by per-param policies: on missing — `abort|default|ask|skip`;
on invalid (regexp, then type conversion) — `abort|ask|default|skip_raw_warn|skip_param`. A global `FORBID_ASK_IN_AUTO` flag blocks `ask` policies. 

Returns a dict of validated values keyed by param name; skipped params are omitted. 

All user-facing messages are constants at the top of the script.

Using example:

```
import paramhelper

params_desc = json.dumps([
    {
        "name": "user", "short": "u",
        "prompt": "Имя пользователя",
        "type": "string",
        "regexp": r"[A-Za-z0-9_]{3,}",
        "default": "guest",
        "on_auto_missing": "default",
        "on_auto_invalid": "ask"
    },
    {
        "name": "age", "short": "a",
        "prompt": "Возраст",
        "type": "number",
        "default": 25,
        "on_auto_missing": "abort",
        "on_auto_invalid": "skip_raw_warn"
    },
    {
        "name": "verbose", "short": "v",
        "prompt": "Подробный вывод (true/false)",
        "type": "boolean",
        "default": False,
        "on_auto_missing": "skip",
        "on_auto_invalid": "default"
    }
], ensure_ascii=False)

helper = ParamHelper(params_desc)
result = helper.run()
```
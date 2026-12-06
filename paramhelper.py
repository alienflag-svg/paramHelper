import argparse
import json
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

# ========== ОБЩИЕ ОПЦИИ (КОНСТАНТЫ) ==========
INTRO_PROMPT = "=== Ввод параметров ==="
INVALID_INPUT_MSG = "Ошибка: введённое значение не прошло проверку."
AUTO_MISSING_MSG = "Параметр '{}' не передан и не может быть запрошен в авто-режиме."
AUTO_INVALID_MSG = "Параметр '{}' не прошёл валидацию в авто-режиме."
ASK_FORBIDDEN_IN_AUTO_MSG = "Запрос ввода в авто-режиме запрещён для параметра '{}'."
SKIP_RAW_WARN_MSG = "Предупреждение: параметр '{}' не прошёл валидацию, значение сохранено как есть: {!r}"

# Глобальный запрет на запрос ввода в авто-режиме для ВСЕХ параметров
FORBID_ASK_IN_AUTO = False   # True / False


class ParamHelper:
    def __init__(self, params_json: str, auto_mode: bool|None = None):
        self.params: List[Dict[str, Any]] = json.loads(params_json)
        self.auto = auto_mode
        self.results: Dict[str, Any] = {}

    def _convert_type(self, value_str: str, typ: str) -> Tuple[bool, Any]:
        typ_lower = typ.lower()
        if typ_lower == "string":
            return True, value_str
        if typ_lower == "number":
            try:
                return True, float(value_str)
            except ValueError:
                return False, None
        if typ_lower == "boolean":
            low = value_str.strip().lower()
            if low in ("true", "1", "yes", "y", "да"):
                return True, True
            if low in ("false", "0", "no", "n", "нет"):
                return True, False
            return False, None
        return True, value_str  # неизвестный тип — как строка

    def _validate(self, value_str: str, param: Dict[str, Any]) -> Tuple[bool, Any]:
        pattern = param.get("regexp", "")
        if pattern and not re.fullmatch(pattern, value_str):
            return False, None
        return self._convert_type(value_str, param.get("type", "string"))

    def _ask_interactive(self, prompt_text: str, candidate: Optional[Any],
                        param: Dict[str, Any]) -> Tuple[bool, Any]:
        """Цикл интерактивного ввода. Возвращает (got_value, value)."""
        while True:
            user_input = input(prompt_text).strip()
            if user_input == "":
                if candidate is not None:
                    ok, converted = self._validate(str(candidate), param)
                    if ok:
                        return True, converted
                    print(INVALID_INPUT_MSG)
                    continue
                return False, None  # пропуск параметра
            ok, converted = self._validate(user_input, param)
            if ok:
                return True, converted
            print(INVALID_INPUT_MSG)

    def _process_one(self, param: Dict[str, Any], cli_value: Optional[str]):
        name = param["name"]
        default = param.get("default")
        prompt_hint = param.get("prompt", name)

        candidate = cli_value if cli_value is not None else default

        # ---------- ИНТЕРАКТИВНЫЙ РЕЖИМ ----------
        if not self.auto:
            prompt_text = (f"{prompt_hint} [{candidate}]: " if candidate is not None
                           else f"{prompt_hint}: ")
            got, value = self._ask_interactive(prompt_text, candidate, param)
            if got:
                self.results[name] = value
            return

        # ---------- АВТОМАТИЧЕСКИЙ РЕЖИМ ----------
        policy_missing = param.get("on_auto_missing", "skip")
        policy_invalid = param.get("on_auto_invalid", "skip_param")

        # Случай 1: значения нет (ни CLI, ни default)
        if candidate is None:
            if policy_missing == "abort":
                print(AUTO_MISSING_MSG.format(name))
                sys.exit(1)
            elif policy_missing == "default":
                pass  # default тоже None — пропускаем
            elif policy_missing == "ask":
                if FORBID_ASK_IN_AUTO:
                    print(ASK_FORBIDDEN_IN_AUTO_MSG.format(name))
                    sys.exit(1)
                got, value = self._ask_interactive(f"{prompt_hint}: ", None, param)
                if got:
                    self.results[name] = value
            elif policy_missing == "skip":
                pass
            return

        # Случай 2: значение есть — валидируем
        ok, converted = self._validate(str(candidate), param)
        if ok:
            self.results[name] = converted
            return

        # Валидация не прошла — применяем политику
        if policy_invalid == "abort":
            print(AUTO_INVALID_MSG.format(name))
            sys.exit(1)
        elif policy_invalid == "ask":
            if FORBID_ASK_IN_AUTO:
                print(ASK_FORBIDDEN_IN_AUTO_MSG.format(name))
                sys.exit(1)
            got, value = self._ask_interactive(f"{prompt_hint}: ", None, param)
            if got:
                self.results[name] = value
        elif policy_invalid == "default":
            if default is not None:
                ok2, converted2 = self._validate(str(default), param)
                if ok2:
                    self.results[name] = converted2
        elif policy_invalid == "skip_raw_warn":
            print(SKIP_RAW_WARN_MSG.format(name, candidate))
            self.results[name] = candidate
        elif policy_invalid == "skip_param":
            pass

    def run(self) -> Dict[str, Any]:
        print(INTRO_PROMPT)
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("--auto", action="store_true")
        for p in self.params:
            flags = [f"--{p['name']}"]
            if p.get("short"):
                flags.append(f"-{p['short']}")
            parser.add_argument(*flags, dest=p["name"], default=None)
        args, _ = parser.parse_known_args()

        if self.auto is None:
            if args.auto:
                self.auto = True
            else:
                self.auto = False
        

        for p in self.params:
            self._process_one(p, getattr(args, p["name"], None))
        return self.results


# ========== ПРИМЕР ИСПОЛЬЗОВАНИЯ ==========
if __name__ == "__main__":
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
    print("\nРезультат:", result)
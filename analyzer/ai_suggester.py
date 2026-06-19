import torch
from transformers import AutoTokenizer, AutoModel
import numpy as np
import difflib
import re
import ast
import subprocess
import tempfile
import json
import os

MODEL_NAME = "microsoft/codebert-base"

print("Loading CodeBERT model...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModel.from_pretrained(MODEL_NAME)
model.eval()
print("CodeBERT loaded!")

DIRECT_FIXES = {
    "prin": "print", "primt": "print", "prnt": "print",
    "pint": "print", "pirnt": "print", "rint": "print",
    "lenn": "len", "rrange": "range", "inpt": "input",
    "imput": "input", "retun": "return", "retur": "return",
    "improt": "import", "inport": "import",
    "mathh": "math", "maths": "math", "maath": "math",
    "numppy": "numpy", "pandass": "pandas",
    "randdom": "random", "datettime": "datetime",
    "oss": "os", "syss": "sys", "jsoon": "json","raduis": "radius", "raduis": "radius",
    "perimetre": "perimeter", "perimetr": "perimeter",
    "are": "area", "arre": "area",
    "reslt": "result", "resut": "result",
    "nam": "name", "nme": "name",
    "lenght": "length", "widht": "width",
    "heigth": "height", "averge": "average",
    "retunr": "return", "pritn": "print",
    "numbr": "number", "valeu": "value",
    "totla": "total", "scoree": "score"
}

COMMON_MODULES = {
    "mathh": "math", "maths": "math", "maath": "math",
    "numppy": "numpy", "pandass": "pandas",
    "randdom": "random", "datettime": "datetime",
    "oss": "os", "syss": "sys", "jsoon": "json"
}

ERROR_KEYWORDS = {
    "syntax_error": ["expected", "syntax", "invalid",
                     "missing", "unexpected", "colon",
                     "parsing", "illegal", "unmatched",
                     "was never closed"],
    "indentation_error": ["indent", "indentation", "unindent"],
    "undefined_variable": ["undefined", "not defined",
                           "nameerror", "is not defined"],
    "type_error": ["type", "unsupported", "operand",
                   "typeerror", "not subscriptable"],
    "import_error": ["import", "module", "no module"],
    "division_by_zero": ["division", "zero", "zerodivision"],
    "logic_error": ["logic", "wrong", "incorrect"],
    "code_smell": ["long", "unused", "duplicate", "complex"]
}

BUILTIN_CANDIDATES = [
    "print", "input", "len", "range", "int", "str", "float",
    "list", "dict", "set", "tuple", "type", "isinstance",
    "enumerate", "zip", "map", "filter", "sorted", "reversed",
    "max", "min", "sum", "abs", "round", "format", "super",
    "True", "False", "None", "math", "os", "sys", "random",
    "datetime", "json", "numpy", "pandas", "append", "extend",
    "result", "value", "number", "numbers", "name", "data",
    "count", "index", "total", "average", "score", "area",
    "radius", "height", "width", "length", "size", "output",
    "temp", "error", "message", "response", "perimeter",
    "calculate", "compute", "process", "return", "items",
    "values", "keys", "get", "pop", "insert", "remove"
]


def get_code_embedding(code_snippet):
    inputs = tokenizer(
        code_snippet,
        return_tensors="pt",
        max_length=512,
        truncation=True,
        padding=True
    )
    with torch.no_grad():
        outputs = model(**inputs)
    embedding = outputs.last_hidden_state[:, 0, :].squeeze()
    return embedding.numpy()


def classify_error(message, code=""):
    message_lower = message.lower()
    code_lower = code.lower()
    scores = {k: 0 for k in ERROR_KEYWORDS}
    for error_class, keywords in ERROR_KEYWORDS.items():
        for keyword in keywords:
            if keyword in message_lower:
                scores[error_class] += 3
            if keyword in code_lower:
                scores[error_class] += 1
    try:
        text = f"error: {message} code: {code[:200]}"
        emb = get_code_embedding(text)
        norm = float(np.linalg.norm(emb))
        if norm > 20:
            scores["syntax_error"] += 1
    except Exception:
        pass
    best = max(scores, key=scores.get)
    score = scores[best]
    if score == 0:
        best = "logic_error"
    confidence = round(min(0.95, 0.60 + score * 0.05), 2)
    return best, confidence


def get_explanation(error_type, message, line):
    explanations = {
        "syntax_error": f"Line {line}: Syntax error — {message}. Check for missing colons, brackets, or quotes.",
        "indentation_error": f"Line {line}: Wrong indentation. Make sure all lines inside if/for/def are indented equally.",
        "undefined_variable": f"Line {line}: Variable or function name is wrong. Check spelling — it may be a typo.",
        "type_error": f"Line {line}: Incompatible data types. You may be mixing strings and numbers — use str() to convert.",
        "import_error": f"Line {line}: Module not found. Install it using: pip install <module-name>",
        "division_by_zero": f"Line {line}: Division by zero detected. Add a check before dividing.",
        "logic_error": f"Line {line}: Logic error — {message}. Check your conditions and calculations carefully.",
        "code_smell": f"Line {line}: Code quality issue — {message}"
    }
    return explanations.get(error_type, f"Line {line}: {message}")


def extract_all_names(code):
    names = []
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                names.append(node.id)
            elif isinstance(node, ast.FunctionDef):
                names.append(node.name)
            elif isinstance(node, ast.arg):
                names.append(node.arg)
    except Exception:
        names = re.findall(r'\b([a-zA-Z_]\w*)\b', code)
    return list(set(names))


def find_best_match(word, candidates, cutoff=0.5):
    matches = difflib.get_close_matches(
        word, candidates, n=1, cutoff=cutoff
    )
    if matches:
        return matches[0]
    return None


def fix_direct_typos(code):
    """Fix common known typos directly"""
    fixed = code
    for bad, good in DIRECT_FIXES.items():
        fixed = re.sub(
            r'\b' + re.escape(bad) + r'\b',
            good, fixed
        )
    return fixed


def fix_imports(code):
    lines = code.splitlines()
    fixed = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("import ") or \
           stripped.startswith("from "):
            for wrong, correct in COMMON_MODULES.items():
                if wrong in line:
                    line = line.replace(wrong, correct)
        fixed.append(line)
    return "\n".join(fixed)


def fix_missing_colons(code):
    lines = code.splitlines()
    fixed = []
    keywords = ["def ", "if ", "else", "elif ", "for ",
                "while ", "class ", "try", "except",
                "finally", "with "]
    for line in lines:
        stripped = line.strip()
        if any(stripped.startswith(k) for k in keywords):
            if not stripped.endswith(":") and \
               not stripped.endswith("\\") and \
               stripped != "":
                line = line.rstrip() + ":"
        fixed.append(line)
    return "\n".join(fixed)


def fix_string_concatenation(code):
    lines = code.splitlines()
    fixed = []
    for line in lines:
        new_line = re.sub(
            r'(".*?")\s*\+\s*(?!str\()([a-zA-Z_]\w*)',
            lambda m: f'{m.group(1)} + str({m.group(2)})',
            line
        )
        new_line = re.sub(
            r"('.*?')\s*\+\s*(?!str\()([a-zA-Z_]\w*)",
            lambda m: f"{m.group(1)} + str({m.group(2)})",
            new_line
        )
        fixed.append(new_line)
    return "\n".join(fixed)


def fix_division_by_zero(code):
    lines = code.splitlines()
    fixed = []
    for line in lines:
        if re.search(r'/\s*0\b', line):
            indent = len(line) - len(line.lstrip())
            sp = " " * indent
            var_match = re.search(
                r'(\w+)\s*=\s*(\w+)\s*/\s*0', line
            )
            if var_match:
                result_var = var_match.group(1)
                num_var = var_match.group(2)
                fixed.append(
                    f"{sp}denominator = 1  # Fix: was 0"
                )
                fixed.append(f"{sp}if denominator != 0:")
                fixed.append(
                    f"{sp}    {result_var} = "
                    f"{num_var} / denominator"
                )
                fixed.append(f"{sp}else:")
                fixed.append(f"{sp}    {result_var} = 0")
                continue
        fixed.append(line)
    return "\n".join(fixed)


def fix_variable_typos(code):
    try:
        defined_names = extract_all_names(code)
        all_candidates = list(
            set(defined_names + BUILTIN_CANDIDATES)
        )

        with tempfile.NamedTemporaryFile(
            suffix=".py", mode="w",
            delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            fname = f.name

        result = subprocess.run(
            ["pylint", fname, "--output-format=json",
             "--disable=C0114,C0115,C0116,C0301"],
            capture_output=True, text=True
        )
        os.unlink(fname)

        try:
            issues = json.loads(result.stdout)
        except Exception:
            issues = []

        undefined_names = {}
        for issue in issues:
            if issue.get("symbol") == "undefined-variable":
                msg = issue.get("message", "")
                match = re.search(r"'(\w+)'", msg)
                if match:
                    bad_name = match.group(1)
                    line_no = issue.get("line", 1)
                    undefined_names[bad_name] = line_no

        if not undefined_names:
            return code

        replacements = {}
        for bad_name in undefined_names:
            if bad_name in all_candidates:
                continue
            best = find_best_match(
                bad_name, all_candidates, cutoff=0.5
            )
            if best and best != bad_name:
                replacements[bad_name] = best

        fixed_code = code
        for bad, good in replacements.items():
            fixed_code = re.sub(
                r'\b' + re.escape(bad) + r'\b',
                good, fixed_code
            )
        return fixed_code

    except Exception:
        return code


def fix_indentation(code):
    lines = code.splitlines()
    fixed = []
    indent_level = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            fixed.append("")
            continue
        if any(stripped.startswith(k) for k in
               ["else:", "elif ", "except", "finally:"]):
            indent_level = max(0, indent_level - 1)
        fixed.append("    " * indent_level + stripped)
        if stripped.endswith(":"):
            indent_level += 1
        if any(stripped.startswith(k) for k in
               ["return ", "return\n", "break",
                "continue", "pass"]):
            indent_level = max(0, indent_level - 1)
    return "\n".join(fixed)


def complete_fix(code):
    """Apply ALL fixes to produce fully corrected code"""
    # Step 1: Fix direct known typos first
    fixed = fix_direct_typos(code)
    # Step 2: Fix imports
    fixed = fix_imports(fixed)
    # Step 3: Fix remaining variable typos
    fixed = fix_variable_typos(fixed)
    # Step 4: Fix missing colons
    fixed = fix_missing_colons(fixed)
    # Step 5: Fix string concatenation
    fixed = fix_string_concatenation(fixed)
    # Step 6: Fix division by zero
    fixed = fix_division_by_zero(fixed)
    # Step 7: Fix indentation
    fixed = fix_indentation(fixed)
    if not fixed.endswith("\n"):
        fixed += "\n"
    return fixed


def suggest_fix(code, error):
    error_type, confidence = classify_error(
        error.get("message", ""), code
    )
    explanation = get_explanation(
        error_type,
        error.get("message", ""),
        error.get("line", 0)
    )
    fixed_code = complete_fix(code)
    return {
        "error_type": error_type,
        "confidence": confidence,
        "explanation": explanation,
        "fixed_code": fixed_code
    }
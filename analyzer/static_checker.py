import subprocess
import json
import tempfile
import os

def run_pylint(source_code):
    with tempfile.NamedTemporaryFile(
        suffix=".py", mode="w", delete=False, encoding="utf-8"
    ) as f:
        f.write(source_code)
        fname = f.name

    result = subprocess.run(
        ["pylint", fname,
         "--output-format=json",
         "--disable=C0114,C0115,C0116,C0301,C0303,C0304,C0305,W0611,C0103,C0321,W0107,C0411,C0412,C0413"],
        capture_output=True, text=True
    )
    os.unlink(fname)

    try:
        issues = json.loads(result.stdout)
    except:
        issues = []

    return [{
        "line": i["line"],
        "col": i["column"],
        "type": i["type"],
        "symbol": i["symbol"],
        "message": i["message"]
    } for i in issues]

def detect_runtime_errors(source_code):
    """Detect potential runtime errors by analyzing AST"""
    import ast
    runtime_errors = []
    try:
        tree = ast.parse(source_code)
        for node in ast.walk(tree):
            # Detect division by zero
            if isinstance(node, ast.BinOp):
                if isinstance(node.op, ast.Div):
                    if isinstance(node.right, ast.Constant):
                        if node.right.value == 0:
                            runtime_errors.append({
                                "line": node.lineno,
                                "type": "RuntimeError",
                                "symbol": "division-by-zero",
                                "message": "Division by zero detected"
                            })
            # Detect index out of range risk
            if isinstance(node, ast.Subscript):
                runtime_errors.append({
                    "line": node.lineno,
                    "type": "RuntimeWarning",
                    "symbol": "possible-index-error",
                    "message": "Possible IndexError — validate index before use"
                })
    except:
        pass
    return runtime_errors

def detect_code_smells(source_code):
    """Detect code smells like long functions, unused variables"""
    import ast
    smells = []
    try:
        tree = ast.parse(source_code)
        for node in ast.walk(tree):
            # Long function detection
            if isinstance(node, ast.FunctionDef):
                func_lines = (node.end_lineno - node.lineno)
                if func_lines > 20:
                    smells.append({
                        "line": node.lineno,
                        "type": "CodeSmell",
                        "symbol": "long-function",
                        "message": f"Function '{node.name}' is {func_lines} lines long — consider splitting it"
                    })
    except:
        pass
    return smells
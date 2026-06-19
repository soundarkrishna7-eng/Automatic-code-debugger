import ast
import tokenize
import io


def parse_code(source_code):
    errors = []
    try:
        tree = ast.parse(source_code)
        return tree, errors
    except SyntaxError as e:
        errors.append({
            "type": "SyntaxError",
            "line": e.lineno,
            "message": str(e.msg),
            "text": str(e.text).strip() if e.text else ""
        })
        return None, errors


def extract_features(source_code):
    features = {
        "variables": [],
        "functions": [],
        "loops": [],
        "conditions": [],
        "imports": [],
        "total_lines": len(source_code.splitlines()),
        "has_error": False
    }
    try:
        tree = ast.parse(source_code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                features["variables"].append(node.id)
            elif isinstance(node, ast.FunctionDef):
                features["functions"].append(node.name)
            elif isinstance(node, (ast.For, ast.While)):
                features["loops"].append(type(node).__name__)
            elif isinstance(node, ast.If):
                features["conditions"].append("If")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    features["imports"].append(alias.name)
    except SyntaxError:
        features["has_error"] = True
    return features


def tokenize_code(source_code):
    tokens = []
    try:
        readline = io.StringIO(source_code).readline
        for tok in tokenize.generate_tokens(readline):
            if tok.type not in (tokenize.NEWLINE,
                                tokenize.NL,
                                tokenize.COMMENT,
                                tokenize.ENCODING):
                tokens.append(tok.string)
    except tokenize.TokenError:
        tokens = source_code.split()
    return tokens
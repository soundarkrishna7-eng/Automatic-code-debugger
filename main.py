from analyzer.ast_parser import (
    parse_code, extract_features, tokenize_code
)
from analyzer.static_checker import (
    run_pylint, detect_runtime_errors, detect_code_smells
)
from analyzer.ai_suggester import (
    classify_error, suggest_fix,
    get_explanation, complete_fix
)


def analyze_and_fix(source_code):
    results = {
        "syntax_errors": [],
        "static_issues": [],
        "runtime_errors": [],
        "code_smells": [],
        "features": {},
        "tokens": [],
        "ai_suggestions": [],
        "final_fixed_code": complete_fix(source_code)
    }

    results["features"] = extract_features(source_code)
    results["tokens"] = tokenize_code(source_code)[:20]

    tree, syntax_errors = parse_code(source_code)
    results["syntax_errors"] = syntax_errors

    pylint_issues = run_pylint(source_code)
    results["static_issues"] = pylint_issues

    results["runtime_errors"] = detect_runtime_errors(
        source_code
    )
    results["code_smells"] = detect_code_smells(source_code)

    all_errors = (
        syntax_errors + pylint_issues +
        results["runtime_errors"]
    )
    all_errors = [
        e for e in all_errors
        if e.get('type') not in ('convention', 'refactor')
    ]

    for err in all_errors[:3]:
        suggestion = suggest_fix(source_code, err)
        results["ai_suggestions"].append(suggestion)

    # Generate ONE final complete fixed code
    results["final_fixed_code"] = complete_fix(source_code)

    return results


if __name__ == "__main__":
    test_code = """import mathh

def calculate_area(radius)
    pi = 3.14159
    area = pi * raduis * raduis
    perimetre = 2 * pi * radius
    print("Area: " + area)
    print("Perimeter: " + perimetre)
    return are

calculate_area(7)
"""
    print("=" * 50)
    print("AI CODE DEBUGGER - M.Tech Level")
    print("=" * 50)
    output = analyze_and_fix(test_code)

    print(f"\nSYNTAX ERRORS ({len(output['syntax_errors'])} found)")
    for e in output["syntax_errors"]:
        print(f"  Line {e['line']}: {e['message']}")

    print(f"\nSTATIC ISSUES ({len(output['static_issues'])} found)")
    for e in output["static_issues"]:
        print(f"  Line {e['line']}: {e['message']}")

    print(f"\nFINAL FIXED CODE:")
    print(output["final_fixed_code"])
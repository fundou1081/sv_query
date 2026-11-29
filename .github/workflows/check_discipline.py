#!/usr/bin/env python3
"""纪律校验脚本 - 在代码提交时自动检查"""

import os
import subprocess
import sys


def check_regex():
    """Run the semantic text-heuristic scanner (P199.20)."""
    result = subprocess.run(
        [sys.executable, "tools/check_semantic_regex.py"],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        return []
    lines = [ln for ln in result.stdout.splitlines()
             if "[new]" in ln or "cannot load baseline" in ln]
    return lines or [result.stdout.strip() or result.stderr.strip()
                     or f"scanner rc={result.returncode}"]

def check_file_structure():
    """检测文件结构"""
    errors = []
    src_dir = "src/sv_query/trace"

    # 检查深度 (排除 __pycache__ 等系统目录 + _archived 归档目录)
    EXCLUDED_DIRS = {"__pycache__", ".git", ".pytest_cache", ".ruff_cache", "node_modules", "_archived", "_archived_dot"}
    for root, dirs, _files in os.walk(src_dir):
        # os.walk 允许就地修改 dirs 来排除子树
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        depth = root.replace(src_dir, '').count(os.sep)
        if depth > 3:
            errors.append(f"目录过深: {root}")

    return errors

def check_imports():
    """检测禁止的导入"""
    errors = []
    forbidden = ['igraph', 'graphviz']

    EXCLUDED_DIRS = {"__pycache__", ".git", ".pytest_cache", ".ruff_cache", "node_modules"}
    for root, dirs, files in os.walk('src/sv_query'):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        for f in files:
            if f.endswith('.py') and f != '__init__.py':
                path = os.path.join(root, f)
                with open(path) as fp:
                    content = fp.read()
                    for lib in forbidden:
                        if f'import {lib}' in content:
                            errors.append(f"禁止导入 {lib} 在 {path}")
    return errors

def main():
    print("检查开发纪律...")

    errors = []

    # 1. 正则检测
    regex_err = check_regex()
    if regex_err:
        errors.append("正则使用违规 (用于源码分析):")
        errors.extend(regex_err[:5])

    # 2. 文件结构
    struct_err = check_file_structure()
    errors.extend(struct_err)

    # 3. 禁止导入
    import_err = check_imports()
    errors.extend(import_err)

    if errors:
        print("❌ 纪律违规:")
        for e in errors[:10]:
            print(f"  {e}")
        if len(errors) > 10:
            print(f"  ... 还有 {len(errors)-10} 条")
        return 1

    print("✅ 纪律校验通过")
    return 0

if __name__ == "__main__":
    sys.exit(main())

"""Python AST parser using standard library `ast`."""

import ast
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from repolens.parsers.base import (
    BaseParser,
    ParsedClass,
    ParsedFunction,
    ParsedImport,
    ParsedRoute,
    ParsedSource,
)

AUTH_DECORATOR_KEYWORDS = {
    "login_required",
    "jwt_required",
    "auth_required",
    "authenticated",
    "requires_auth",
    "token_required",
    "permission_required",
    "admin_required",
    "authenticate",
    "verify_token",
}

AUTH_DEPENDENCY_KEYWORDS = {
    "current_user",
    "auth",
    "token",
    "jwt",
    "credential",
    "security",
    "oauth2",
    "api_key",
}


class PythonParser(BaseParser):
    """Parses Python source files using AST with source spans and route evidence."""

    def can_parse(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in {".py", ".pyw"}

    def parse(self, file_path: Path, content: str, rel_path: str) -> ParsedSource:
        try:
            tree = ast.parse(content, filename=str(file_path))
        except SyntaxError as e:
            return ParsedSource(
                file_path=rel_path,
                language="Python",
                syntax_valid=False,
                error_message=f"SyntaxError at line {e.lineno}:{e.offset} - {e.msg}",
            )
        except Exception as e:
            return ParsedSource(
                file_path=rel_path,
                language="Python",
                syntax_valid=False,
                error_message=str(e),
            )

        imports: List[ParsedImport] = []
        classes: List[ParsedClass] = []
        functions: List[ParsedFunction] = []
        routes: List[ParsedRoute] = []
        exports: List[str] = []
        env_vars: Set[str] = set()
        db_models: List[str] = []

        # 1. Imports and Environment variables
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(
                        ParsedImport(
                            module=alias.name,
                            imported_names=[],
                            alias=alias.asname,
                            is_relative=False,
                            line_number=node.lineno,
                            column=getattr(node, "col_offset", None),
                            end_line_number=getattr(node, "end_lineno", None),
                            end_column=getattr(node, "end_col_offset", None),
                        )
                    )
            elif isinstance(node, ast.ImportFrom):
                mod_name = ("." * node.level) + (node.module or "")
                names = [n.name for n in node.names]
                imports.append(
                    ParsedImport(
                        module=mod_name,
                        imported_names=names,
                        is_relative=node.level > 0,
                        line_number=node.lineno,
                        column=getattr(node, "col_offset", None),
                        end_line_number=getattr(node, "end_lineno", None),
                        end_column=getattr(node, "end_col_offset", None),
                    )
                )

            # os.getenv("...") / os.environ["..."]
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr in {"getenv", "get"}:
                    if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                        env_vars.add(node.args[0].value)
            elif isinstance(node, ast.Subscript):
                if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                    if isinstance(node.value, ast.Attribute) and node.value.attr == "environ":
                        env_vars.add(node.slice.value)

            # __all__ exports
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "__all__":
                        if isinstance(node.value, (ast.List, ast.Tuple)):
                            for elt in node.value.elts:
                                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                    exports.append(elt.value)

        # 2. Top-level and class-level definitions
        db_base_names = {"Base", "Model", "DeclarativeBase", "Document", "SQLModel", "db.Model"}
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn = self._parse_function(node)
                functions.append(fn)
                route = self._check_route(node)
                if route:
                    routes.append(route)

            elif isinstance(node, ast.ClassDef):
                cls_obj = self._parse_class(node)
                classes.append(cls_obj)

                # Check if it's a database model
                if any(b in db_base_names or b.endswith("Model") or b.endswith("Base") for b in cls_obj.base_classes):
                    db_models.append(cls_obj.name)

                # Check methods inside class for routes (e.g. Django/Flask class-based views)
                for method_node in node.body:
                    if isinstance(method_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        m_route = self._check_route(method_node, class_name=cls_obj.name)
                        if m_route:
                            routes.append(m_route)

        return ParsedSource(
            file_path=rel_path,
            language="Python",
            imports=imports,
            classes=classes,
            functions=functions,
            routes=routes,
            exports=exports,
            env_vars=sorted(list(env_vars)),
            db_models=db_models,
            syntax_valid=True,
        )

    def _parse_function(self, node: ast.AST) -> ParsedFunction:
        is_async = isinstance(node, ast.AsyncFunctionDef)
        name = getattr(node, "name", "unknown")
        args: List[str] = []
        if hasattr(node, "args") and hasattr(node.args, "args"):
            args = [a.arg for a in node.args.args if a.arg not in {"self", "cls"}]

        decorators = [self._decorator_to_str(d) for d in getattr(node, "decorator_list", [])]
        docstring = ast.get_docstring(node)

        calls: List[str] = []
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name):
                    calls.append(child.func.id)
                elif isinstance(child.func, ast.Attribute):
                    calls.append(child.func.attr)

        return ParsedFunction(
            name=name,
            args=args,
            is_async=is_async,
            decorators=decorators,
            line_number=getattr(node, "lineno", 1),
            column=getattr(node, "col_offset", None),
            end_line_number=getattr(node, "end_lineno", None),
            end_column=getattr(node, "end_col_offset", None),
            docstring=docstring,
            calls=calls[:30],
        )

    def _parse_class(self, node: ast.ClassDef) -> ParsedClass:
        base_classes: List[str] = []
        for b in node.bases:
            if isinstance(b, ast.Name):
                base_classes.append(b.id)
            elif isinstance(b, ast.Attribute):
                val_id = getattr(b.value, "id", "")
                base_classes.append(f"{val_id}.{b.attr}")

        methods: List[ParsedFunction] = []
        fields: List[str] = []

        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                methods.append(self._parse_function(item))
            elif isinstance(item, ast.AnnAssign):
                if isinstance(item.target, ast.Name):
                    fields.append(item.target.id)
            elif isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name):
                        fields.append(target.id)

        return ParsedClass(
            name=node.name,
            base_classes=base_classes,
            methods=methods,
            fields=fields,
            line_number=getattr(node, "lineno", 1),
            column=getattr(node, "col_offset", None),
            end_line_number=getattr(node, "end_lineno", None),
            end_column=getattr(node, "end_col_offset", None),
            docstring=ast.get_docstring(node),
        )

    def _decorator_to_str(self, dec: ast.AST) -> str:
        if isinstance(dec, ast.Name):
            return dec.id
        elif isinstance(dec, ast.Attribute):
            val_id = getattr(dec.value, "id", "")
            return f"{val_id}.{dec.attr}"
        elif isinstance(dec, ast.Call):
            return self._decorator_to_str(dec.func)
        return ""

    def _check_route(self, node: ast.AST, class_name: Optional[str] = None) -> Optional[ParsedRoute]:
        decorators = getattr(node, "decorator_list", [])
        all_dec_strings = [self._decorator_to_str(d).lower() for d in decorators]

        # Check for route decorators
        for dec in decorators:
            if isinstance(dec, ast.Call):
                func_repr = self._decorator_to_str(dec.func)
                method = None
                framework = "unknown"

                # FastAPI / Starlette style: @app.get("/path"), @router.post("/path")
                for http_m in ["get", "post", "put", "delete", "patch", "options", "head"]:
                    if func_repr.lower().endswith(f".{http_m}"):
                        method = http_m.upper()
                        framework = "FastAPI"
                        break

                # Flask style: @app.route("/path", methods=["POST"])
                if func_repr.lower().endswith(".route"):
                    framework = "Flask"
                    method = "GET"
                    for kw in dec.keywords:
                        if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                            methods_list = [
                                elt.value for elt in kw.value.elts if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                            ]
                            if methods_list:
                                method = "/".join(methods_list)

                if method and dec.args:
                    first_arg = dec.args[0]
                    if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
                        path = first_arg.value
                        fn_name = getattr(node, "name", "unknown")
                        if class_name:
                            fn_name = f"{class_name}.{fn_name}"

                        # Detect Authentication with evidence
                        auth_required = False
                        auth_evidence = None

                        # Check explicit auth decorators on this handler
                        for dec_str in all_dec_strings:
                            for kw in AUTH_DECORATOR_KEYWORDS:
                                if kw in dec_str:
                                    auth_required = True
                                    auth_evidence = f"decorator:@{dec_str}"
                                    break
                            if auth_required:
                                break

                        # Check FastAPI dependencies in route decorator or parameter defaults
                        if not auth_required:
                            # 1. In decorator keywords e.g. dependencies=[Depends(verify_token)]
                            for kw in dec.keywords:
                                if kw.arg == "dependencies" and isinstance(kw.value, (ast.List, ast.Tuple)):
                                    for dep_node in kw.value.elts:
                                        dep_str = ast.dump(dep_node).lower()
                                        if any(k in dep_str for k in AUTH_DEPENDENCY_KEYWORDS):
                                            auth_required = True
                                            auth_evidence = f"dependency:{dep_str}"
                                            break

                            # 2. In function parameters with Depends(...) default
                            if hasattr(node, "args") and hasattr(node.args, "defaults"):
                                for d in getattr(node.args, "defaults", []):
                                    dumped = ast.dump(d).lower()
                                    if "depends" in dumped and any(k in dumped for k in AUTH_DEPENDENCY_KEYWORDS):
                                        auth_required = True
                                        auth_evidence = f"param_dependency:{dumped}"
                                        break

                        return ParsedRoute(
                            path=path,
                            http_method=method,
                            handler_name=fn_name,
                            framework=framework,
                            line_number=getattr(node, "lineno", 1),
                            column=getattr(node, "col_offset", None),
                            end_line_number=getattr(node, "end_lineno", None),
                            end_column=getattr(node, "end_col_offset", None),
                            auth_required=auth_required,
                            auth_evidence=auth_evidence,
                        )
        return None

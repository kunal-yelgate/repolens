"""Advanced unit tests for Python, JavaScript, and TypeScript parsing."""

from pathlib import Path
from repolens.parsers.python import PythonParser
from repolens.parsers.javascript import JavaScriptParser, mask_comments


def test_python_parser_spans_and_methods():
    parser = PythonParser()
    code = (
        'class Calculator:\n'
        '    """Math calculator."""\n'
        '    def add(self, a: int, b: int) -> int:\n'
        '        return a + b\n'
    )
    parsed = parser.parse(Path("calc.py"), code, "calc.py")
    assert parsed.syntax_valid is True
    assert len(parsed.classes) == 1
    cls_obj = parsed.classes[0]
    assert cls_obj.name == "Calculator"
    assert cls_obj.line_number == 1
    assert cls_obj.column == 0
    assert len(cls_obj.methods) == 1
    method = cls_obj.methods[0]
    assert method.name == "add"
    assert method.args == ["a", "b"]
    assert method.line_number == 3


def test_python_route_auth_detection_precision():
    parser = PythonParser()
    code = (
        'from fastapi import FastAPI, Depends\n\n'
        'app = FastAPI()\n\n'
        '@app.get("/public")\n'
        'def public_endpoint():\n'
        '    return {"msg": "hello"}\n\n'
        '@app.post("/protected")\n'
        'def protected_endpoint(user = Depends(get_current_user)):\n'
        '    return {"user": user}\n'
    )
    parsed = parser.parse(Path("api.py"), code, "api.py")
    assert len(parsed.routes) == 2

    public_route = next(r for r in parsed.routes if r.path == "/public")
    assert public_route.auth_required is False
    assert public_route.auth_evidence is None

    protected_route = next(r for r in parsed.routes if r.path == "/protected")
    assert protected_route.auth_required is True
    assert protected_route.auth_evidence is not None


def test_python_syntax_error_graceful_handling():
    parser = PythonParser()
    bad_code = "def broken(:"
    parsed = parser.parse(Path("broken.py"), bad_code, "broken.py")
    assert parsed.syntax_valid is False
    assert parsed.error_message is not None
    assert "SyntaxError" in parsed.error_message


def test_js_comment_masking():
    code = (
        '// import fake from "fake-module";\n'
        '/*\n'
        'import bad from "bad-module";\n'
        '*/\n'
        'import { real } from "real-module";\n'
    )
    masked = mask_comments(code)
    assert 'import fake' not in masked
    assert 'import bad' not in masked
    assert 'import { real } from "real-module"' in masked
    # Newlines are preserved
    assert masked.count("\n") == code.count("\n")


def test_js_parser_multiline_imports_and_fake_comment_isolation():
    parser = JavaScriptParser()
    code = (
        '// import { fake } from "fake-pkg";\n'
        'import {\n'
        '    UserService,\n'
        '    AuthService as CustomAuth,\n'
        '} from "./services";\n\n'
        'import type { UserDto } from "./types";\n'
    )
    parsed = parser.parse(Path("index.ts"), code, "index.ts")
    assert parsed.language == "TypeScript"
    assert len(parsed.imports) == 2
    modules = [imp.module for imp in parsed.imports]
    assert "fake-pkg" not in modules
    assert "./services" in modules
    assert "./types" in modules

    services_imp = next(imp for imp in parsed.imports if imp.module == "./services")
    assert "UserService" in services_imp.imported_names
    assert "AuthService" in services_imp.imported_names

    types_imp = next(imp for imp in parsed.imports if imp.module == "./types")
    assert types_imp.is_type_only is True


def test_js_route_auth_detection_precision():
    parser = JavaScriptParser()
    code = (
        'const express = require("express");\n'
        'const router = express.Router();\n\n'
        '// Note that word auth appears in this comment\n'
        'router.get("/public", getPublicData);\n\n'
        'router.post("/private", verifyToken, savePrivateData);\n'
    )
    parsed = parser.parse(Path("routes.js"), code, "routes.js")
    assert len(parsed.routes) == 2

    public_route = next(r for r in parsed.routes if r.path == "/public")
    # Must NOT be marked auth_required simply because "auth" is in the comment above!
    assert public_route.auth_required is False

    private_route = next(r for r in parsed.routes if r.path == "/private")
    assert private_route.auth_required is True
    assert private_route.auth_evidence == "middleware:verifytoken"

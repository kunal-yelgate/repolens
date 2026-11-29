"""JavaScript and TypeScript source code parser with comment masking and route intelligence."""

import re
from pathlib import Path
from typing import List, Optional, Set, Tuple

from repolens.parsers.base import (
    BaseParser,
    ParsedClass,
    ParsedFunction,
    ParsedImport,
    ParsedRoute,
    ParsedSource,
)

AUTH_MIDDLEWARE_NAMES = {
    "auth",
    "authmiddleware",
    "requireauth",
    "verifytoken",
    "checkauth",
    "passport.authenticate",
    "jwtauth",
    "ensureauthenticated",
    "isauthenticated",
    "protect",
    "guard",
    "useguards",
    "authguard",
    "jwtauthguard",
}


def mask_comments(source: str) -> str:
    """
    Mask comments in JavaScript/TypeScript code with spaces, preserving newlines
    so that character offsets and line numbers remain completely intact.
    """
    chars = list(source)
    n = len(chars)
    i = 0
    in_single_quote = False
    in_double_quote = False
    in_template_literal = False

    while i < n:
        c = chars[i]
        next_c = chars[i + 1] if i + 1 < n else ""

        # Handle strings
        if not in_double_quote and not in_template_literal and c == "'" and (i == 0 or chars[i - 1] != "\\"):
            in_single_quote = not in_single_quote
            i += 1
            continue
        if not in_single_quote and not in_template_literal and c == '"' and (i == 0 or chars[i - 1] != "\\"):
            in_double_quote = not in_double_quote
            i += 1
            continue
        if not in_single_quote and not in_double_quote and c == "`" and (i == 0 or chars[i - 1] != "\\"):
            in_template_literal = not in_template_literal
            i += 1
            continue

        if in_single_quote or in_double_quote or in_template_literal:
            i += 1
            continue

        # Single-line comment: // ...
        if c == "/" and next_c == "/":
            while i < n and chars[i] != "\n":
                chars[i] = " "
                i += 1
            continue

        # Multi-line comment: /* ... */
        if c == "/" and next_c == "*":
            chars[i] = " "
            chars[i + 1] = " "
            i += 2
            while i < n:
                if chars[i] == "*" and (i + 1 < n and chars[i + 1] == "/"):
                    chars[i] = " "
                    chars[i + 1] = " "
                    i += 2
                    break
                if chars[i] != "\n":
                    chars[i] = " "
                i += 1
            continue

        i += 1

    return "".join(chars)


class JavaScriptParser(BaseParser):
    """Parses JavaScript and TypeScript source files reliably without regex comment confusion."""

    # Regex patterns on comment-masked code
    IMPORT_ES6 = re.compile(
        r'import\s+(?:type\s+)?(?:(?:\*\s+as\s+(\w+)|([\w,\s{}*]+))\s+from\s+)?[\'"]([^\'"]+)[\'"]',
        re.MULTILINE | re.DOTALL,
    )
    IMPORT_CJS = re.compile(
        r'(?:const|let|var)\s+([\w,\s{}]+)\s*=\s*require\(\s*[\'"]([^\'"]+)[\'"]\s*\)',
        re.MULTILINE,
    )

    EXPORT_DECL = re.compile(
        r'export\s+(?:default\s+)?(?:const|let|var|function|class|type|interface)\s+(\w+)',
        re.MULTILINE,
    )

    FUNCTION_DECL = re.compile(
        r'(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)',
        re.MULTILINE,
    )
    ARROW_FUNCTION = re.compile(
        r'(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*(?::\s*[^=]+)?\s*=>',
        re.MULTILINE,
    )
    CLASS_DECL = re.compile(
        r'(?:export\s+)?class\s+(\w+)(?:\s+extends\s+(\w+))?',
        re.MULTILINE,
    )

    # Express / Fastify route calls: router.get('/path', [middleware], handler)
    EXPRESS_ROUTE = re.compile(
        r'(?:app|router)\.(get|post|put|delete|patch|options|all)\s*\(\s*[\'"]([^\'"]+)[\'"]\s*(?:,\s*([^)]+))?\)',
        re.IGNORECASE | re.DOTALL,
    )

    # NestJS route decorators: @Get('/path'), @UseGuards(...)
    NESTJS_ROUTE = re.compile(
        r'(?:@UseGuards\s*\(([^)]*)\)\s*)?@(Get|Post|Put|Delete|Patch)\s*\(\s*(?:[\'"]([^\'"]*)[\'"])?\s*\)',
        re.IGNORECASE,
    )

    # Next.js App Router route handlers: export async function GET(req)
    NEXTJS_APP_ROUTE = re.compile(
        r'export\s+(?:async\s+)?function\s+(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s*\(',
        re.MULTILINE,
    )

    # Prisma, Mongoose, TypeORM database models
    PRISMA_MODEL = re.compile(r'model\s+(\w+)\s*\{', re.MULTILINE)
    MONGOOSE_MODEL = re.compile(r'mongoose\.model\s*\(\s*[\'"](\w+)[\'"]', re.MULTILINE)
    TYPEORM_ENTITY = re.compile(r'@Entity\s*\(\s*(?:[\'"](\w+)[\'"])?\s*\)\s*(?:export\s+)?class\s+(\w+)', re.MULTILINE)

    def can_parse(self, file_path: Path) -> bool:
        ext = file_path.suffix.lower()
        return ext in {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".prisma"}

    def parse(self, file_path: Path, content: str, rel_path: str) -> ParsedSource:
        is_ts = file_path.suffix.lower() in {".ts", ".tsx", ".mts", ".cts"}
        lang_name = "TypeScript" if is_ts else "JavaScript"
        if file_path.suffix.lower() == ".prisma":
            lang_name = "Prisma"

        imports: List[ParsedImport] = []
        classes: List[ParsedClass] = []
        functions: List[ParsedFunction] = []
        routes: List[ParsedRoute] = []
        exports: List[str] = []
        env_vars: Set[str] = set()
        db_models: List[str] = []

        # Mask comments so comments never create fake imports, routes, or functions
        clean_code = mask_comments(content)

        # 1. ES6 Imports
        for match in self.IMPORT_ES6.finditer(clean_code):
            raw_match = match.group(0)
            is_type_only = "import type" in raw_match
            names_raw = match.group(1) or match.group(2) or ""
            module = match.group(3)
            names = [
                n.strip().split(" as ")[0].strip()
                for n in names_raw.replace("{", "").replace("}", "").split(",")
                if n.strip()
            ]
            line_no = clean_code[: match.start()].count("\n") + 1
            imports.append(
                ParsedImport(
                    module=module,
                    imported_names=names,
                    is_relative=module.startswith("."),
                    is_type_only=is_type_only,
                    line_number=line_no,
                )
            )

        # 2. CommonJS Imports
        for match in self.IMPORT_CJS.finditer(clean_code):
            names_raw = match.group(1)
            module = match.group(2)
            names = [
                n.strip().split(" as ")[0].strip()
                for n in names_raw.replace("{", "").replace("}", "").split(",")
                if n.strip()
            ]
            line_no = clean_code[: match.start()].count("\n") + 1
            imports.append(
                ParsedImport(
                    module=module,
                    imported_names=names,
                    is_relative=module.startswith("."),
                    is_type_only=False,
                    line_number=line_no,
                )
            )

        # 3. Exports
        for match in self.EXPORT_DECL.finditer(clean_code):
            exports.append(match.group(1))

        # 4. Classes
        for match in self.CLASS_DECL.finditer(clean_code):
            cls_name = match.group(1)
            base_cls = match.group(2)
            bases = [base_cls] if base_cls else []
            line_no = clean_code[: match.start()].count("\n") + 1
            classes.append(
                ParsedClass(
                    name=cls_name,
                    base_classes=bases,
                    line_number=line_no,
                )
            )

        # 5. Functions
        seen_funcs = set()
        for match in self.FUNCTION_DECL.finditer(clean_code):
            fname = match.group(1)
            raw_args = match.group(2)
            args = [a.strip().split(":")[0].strip() for a in raw_args.split(",") if a.strip()]
            line_no = clean_code[: match.start()].count("\n") + 1
            if fname not in seen_funcs:
                seen_funcs.add(fname)
                functions.append(
                    ParsedFunction(
                        name=fname,
                        args=args,
                        line_number=line_no,
                    )
                )

        for match in self.ARROW_FUNCTION.finditer(clean_code):
            fname = match.group(1)
            raw_args = match.group(2)
            args = [a.strip().split(":")[0].strip() for a in raw_args.split(",") if a.strip()]
            line_no = clean_code[: match.start()].count("\n") + 1
            if fname not in seen_funcs:
                seen_funcs.add(fname)
                functions.append(
                    ParsedFunction(
                        name=fname,
                        args=args,
                        line_number=line_no,
                    )
                )

        # 6. Routes & Route-level Auth Detection
        # A. Express / Fastify routes
        for match in self.EXPRESS_ROUTE.finditer(clean_code):
            method = match.group(1).upper()
            route_path = match.group(2)
            middleware_str = match.group(3) or ""
            line_no = clean_code[: match.start()].count("\n") + 1

            # Exact route-level auth detection from middleware arguments
            auth_required = False
            auth_evidence = None
            mid_tokens = [m.strip().lower() for m in middleware_str.split(",")]
            for tok in mid_tokens:
                for kw in AUTH_MIDDLEWARE_NAMES:
                    if kw in tok:
                        auth_required = True
                        auth_evidence = f"middleware:{tok}"
                        break
                if auth_required:
                    break

            routes.append(
                ParsedRoute(
                    path=route_path,
                    http_method=method,
                    handler_name=f"{method.lower()}_{route_path.replace('/', '_').strip('_') or 'root'}",
                    framework="Express",
                    line_number=line_no,
                    auth_required=auth_required,
                    auth_evidence=auth_evidence,
                )
            )

        # B. NestJS routes
        for match in self.NESTJS_ROUTE.finditer(clean_code):
            guards_str = match.group(1) or ""
            method = match.group(2).upper()
            subpath = match.group(3) or ""
            route_path = f"/{subpath.strip('/')}" if subpath else "/"
            line_no = clean_code[: match.start()].count("\n") + 1

            auth_required = False
            auth_evidence = None
            if guards_str and any(k in guards_str.lower() for k in AUTH_MIDDLEWARE_NAMES):
                auth_required = True
                auth_evidence = f"guard:{guards_str.strip()}"

            routes.append(
                ParsedRoute(
                    path=route_path,
                    http_method=method,
                    handler_name=f"nestjs_{method.lower()}",
                    framework="NestJS",
                    line_number=line_no,
                    auth_required=auth_required,
                    auth_evidence=auth_evidence,
                )
            )

        # C. Next.js App Router route handlers
        is_next_route_file = "app/" in rel_path.replace("\\", "/") and (
            rel_path.endswith("route.ts") or rel_path.endswith("route.js")
        )
        if is_next_route_file:
            for match in self.NEXTJS_APP_ROUTE.finditer(clean_code):
                method = match.group(1).upper()
                line_no = clean_code[: match.start()].count("\n") + 1
                # Infer path from directory
                clean_rel = rel_path.replace("\\", "/")
                route_dir = clean_rel.split("app/")[-1].rsplit("/route", 1)[0]
                route_path = f"/{route_dir.strip('/')}" if route_dir else "/"
                routes.append(
                    ParsedRoute(
                        path=route_path,
                        http_method=method,
                        handler_name=method,
                        framework="Next.js",
                        line_number=line_no,
                        auth_required=False,
                    )
                )

        # 7. Environment Variables: process.env.VAR or process.env["VAR"] or import.meta.env.VAR
        env_pattern = re.compile(
            r'process\.env\.([A-Z0-9_]+)|process\.env\[[\'"]([A-Z0-9_]+)[\'"]\]|import\.meta\.env\.([A-Z0-9_]+)'
        )
        for match in env_pattern.finditer(clean_code):
            var_name = match.group(1) or match.group(2) or match.group(3)
            if var_name:
                env_vars.add(var_name)

        # 8. Database Models
        for match in self.PRISMA_MODEL.finditer(clean_code):
            db_models.append(match.group(1))
        for match in self.MONGOOSE_MODEL.finditer(clean_code):
            db_models.append(match.group(1))
        for match in self.TYPEORM_ENTITY.finditer(clean_code):
            entity_name = match.group(2) or match.group(1)
            if entity_name:
                db_models.append(entity_name)

        return ParsedSource(
            file_path=rel_path,
            language=lang_name,
            imports=imports,
            classes=classes,
            functions=functions,
            routes=routes,
            exports=exports,
            env_vars=sorted(list(env_vars)),
            db_models=db_models,
            syntax_valid=True,
        )

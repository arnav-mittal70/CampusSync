from urllib.parse import parse_qsl, urlencode
from app import create_app


class StripApiPrefix:
    """Restore original request path from Vercel rewrite (?__path=...) or /api prefix."""

    def __init__(self, application):
        self.application = application

    def __call__(self, environ, start_response):
        raw_qs = environ.get("QUERY_STRING", "")
        if raw_qs:
            params = parse_qsl(raw_qs, keep_blank_values=True)
            restored_path = None
            remaining = []
            for k, v in params:
                if k == "__path" and restored_path is None:
                    restored_path = v or "/"
                else:
                    remaining.append((k, v))

            if restored_path is not None:
                if not restored_path.startswith("/"):
                    restored_path = "/" + restored_path
                environ["PATH_INFO"] = restored_path
                environ["QUERY_STRING"] = urlencode(remaining)
                return self.application(environ, start_response)

        path = environ.get("PATH_INFO", "")
        for prefix in ("/api/index.py", "/api/index", "/api"):
            if path == prefix:
                environ["PATH_INFO"] = "/"
                break
            if path.startswith(prefix + "/"):
                environ["PATH_INFO"] = path[len(prefix):]
                break

        return self.application(environ, start_response)


app = create_app("production")
app.wsgi_app = StripApiPrefix(app.wsgi_app)

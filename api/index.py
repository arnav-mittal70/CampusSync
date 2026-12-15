from app import create_app


class StripApiPrefix:
    def __init__(self, application):
        self.application = application

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "")

        prefixes = (
            "/api/index.py",
            "/api/index",
            "/api",
        )

        for prefix in prefixes:
            if path == prefix:
                environ["PATH_INFO"] = "/"
                break

            if path.startswith(prefix + "/"):
                environ["PATH_INFO"] = path[len(prefix) :]
                break

        return self.application(environ, start_response)


app = create_app("production")
app.wsgi_app = StripApiPrefix(app.wsgi_app)

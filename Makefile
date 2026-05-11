# Запуск из корня репозитория (один .env с DATABASE_URL).
.PHONY: db-check ws-smoke

db-check:
	python scripts/check_db_schema.py

# Передайте JWT: make ws-smoke TOKEN='eyJ...'
ws-smoke:
	@test -n "$(TOKEN)" || (echo "Usage: make ws-smoke TOKEN=<jwt_access_token>" >&2; exit 2)
	python scripts/ws_smoke.py "$(TOKEN)"

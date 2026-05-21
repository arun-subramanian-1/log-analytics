.PHONY: install build build-docker migrate dev test test-coverage coverage-open lint docker-up docker-down

build:
	./scripts/build-all.sh

build-docker:
	./scripts/build-all.sh --docker

test-coverage:
	./scripts/test-all.sh

coverage-open:
	./scripts/open-coverage.sh

install:
	pip install -e packages/shared-python
	pip install -r apps/bff/requirements.txt
	pip install -r services/ingestion/requirements.txt
	pip install -r services/parser/requirements.txt
	pip install -r services/correlation/requirements.txt
	pip install -r services/resolution/requirements.txt
	pip install -r services/diagnostic/requirements.txt
	pip install -r services/knowledge-base/requirements.txt
	pip install -r services/case-management/requirements.txt
	pip install -r services/notification/requirements.txt
	pip install -r services/auth-adapter/requirements.txt
	cd apps/web && npm install

migrate:
	cd services/case-management && alembic upgrade head

docker-up:
	docker compose up -d

docker-down:
	docker compose down

dev:
	@echo "Run services individually or use docker compose --profile app"

docker-setup:
	./scripts/docker/setup-remote.sh

docker-build:
	./scripts/docker/build-all.sh

docker-up:
	./scripts/docker/compose-up.sh

docker-down:
	./scripts/docker/compose-down.sh

test:
	./scripts/test-all.sh

test-quick:
	pytest -q

lint:
	ruff check apps services packages
	cd apps/web && npm run lint --if-present

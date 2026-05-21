FROM python:3.12-slim
WORKDIR /app
COPY packages/shared-python /packages/shared-python
RUN pip install -e /packages/shared-python
COPY services/auth-adapter/requirements.txt .
RUN pip install -r requirements.txt
COPY services/auth-adapter/app ./app

COPY scripts/docker/portal-entrypoint.sh /usr/local/bin/portal-entrypoint.sh
RUN chmod +x /usr/local/bin/portal-entrypoint.sh
ENTRYPOINT ["/bin/sh", "/usr/local/bin/portal-entrypoint.sh"]

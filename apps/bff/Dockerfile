FROM python:3.12-slim
WORKDIR /app
COPY packages/shared-python /packages/shared-python
RUN pip install -e /packages/shared-python
COPY apps/bff/requirements.txt .
RUN pip install -r requirements.txt
COPY apps/bff/app ./app
ENV SERVICE_NAME=bff

COPY scripts/docker/portal-entrypoint.sh /usr/local/bin/portal-entrypoint.sh
RUN chmod +x /usr/local/bin/portal-entrypoint.sh
ENTRYPOINT ["/bin/sh", "/usr/local/bin/portal-entrypoint.sh"]

FROM python:3.12-slim

WORKDIR /srv/rescue360/backend

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY web/ /srv/rescue360/web/
COPY docs/first_aid/ /srv/rescue360/docs/first_aid/

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

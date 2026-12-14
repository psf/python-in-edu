FROM python:3.14.10-slim-trixie

ENV PYTHONUNBUFFERED=1

WORKDIR /code
COPY requirements.txt /code/
RUN pip install --no-cache-dir -r requirements.txt

COPY python-in-edu/ /code/python-in-edu/
WORKDIR /code/python-in-edu
RUN DJANGO_SECRET_KEY=collectstatic-placeholder DJANGO_ALLOWED_HOSTS=localhost \
    python manage.py collectstatic --noinput

CMD ["gunicorn", "mysite.wsgi"]

release: python manage.py migrate --noinput
web: gunicorn -c gunicorn-cabotage.conf.py mysite.wsgi

# ---------- stage 1: install production Composer dependencies ----------
FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock* ./
RUN composer install --no-dev --no-interaction --no-progress --prefer-dist --optimize-autoloader --no-scripts
COPY src/ src/
RUN composer dump-autoload --no-dev --optimize --classmap-authoritative

# ---------- stage 2: PHP 8.3 + Apache runtime ----------
FROM php:8.3-apache
LABEL org.opencontainers.image.title="airline-backend-php" \
      org.opencontainers.image.description="PHP REST API: auth, prediction records, ML orchestration"

COPY docker/apache.conf /etc/apache2/sites-available/000-default.conf
RUN echo "ServerName localhost" > /etc/apache2/conf-available/servername.conf \
 && a2enconf servername \
 && mkdir -p /var/www/data && chown www-data:www-data /var/www/data

WORKDIR /var/www/html
COPY --from=vendor /app/vendor/ vendor/
COPY src/ src/
COPY public/ public/

ENV DB_PATH=/var/www/data/app.sqlite \
    ML_SERVICE_URL=http://ml-service:5000
EXPOSE 80
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=5 \
  CMD php -r 'exit(@file_get_contents("http://127.0.0.1/api/health") ? 0 : 1);'

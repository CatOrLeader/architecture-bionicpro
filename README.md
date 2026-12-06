# BionicPRO

[Схема входа](Task1/security.drawio) · [Схема отчётности](Task2/reports.drawio)

Запустите стенд командой `docker compose up -d --build` и откройте http://localhost:3000. Для проверки есть два пилота с разными протезами, `user1` и `user2`. Пароль обоих — `password123`.

DAG `daily_reports` в полночь UTC собирает движения за предыдущие сутки. В CSV для каждого протеза указаны дата, число движений и среднее время отклика в миллисекундах. Пустые даты в форме означают последний обработанный день. Если в выбранном периоде есть необработанные сутки, API вернёт HTTP 409.

Keycloak импортирует настройки при первом запуске. Для ранее созданного realm включите PKCE S256 у клиента `reports-frontend`, добавьте аудиторию `reports-api` в access token и укажите фактические `sub` пилотов в привязках CRM. После исправления привязок пересоберите затронутые сутки. Этой же командой можно загрузить пропущенный день, подставив его дату вместо YYYY-MM-DD.

```sh
docker compose exec airflow airflow dags backfill daily_reports --start-date YYYY-MM-DD --end-date YYYY-MM-DD --reset-dagruns --yes
```

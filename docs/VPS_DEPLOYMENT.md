# VPS deployment

This deploys the Flask site, career/mentor ML service, and MySQL on one Linux VPS.
It uses Docker Compose and Caddy for HTTPS. The VPS and a domain name are prerequisites;
the domain's DNS must point to the VPS before Caddy can issue a certificate.

The existing database contains member emails and profile data. This guide preserves it by
restoring a private backup to the VPS. Do not send the backup, `.env`, or account credentials
through chat or a public file-sharing link.

## 1. Prepare the VPS and domain

1. Create an Ubuntu 24.04 LTS VPS with a public IPv4 address and SSH access. The hosting
   provider account and billing must be managed by you.
2. Register a domain and create an `A` record such as `alumni.example.com` pointing to the
   VPS IPv4 address. Allow DNS time to propagate.
3. Configure the provider firewall and Ubuntu firewall to allow SSH, HTTP (80), and HTTPS
   (443). Do not expose MySQL (3306), Flask (5000), or the ML service (8100) to the internet.
4. Install Docker Engine and the Docker Compose plugin using Docker's official Ubuntu
   instructions.
5. Copy the application source to the VPS using SSH/SCP or a private repository. Exclude
   `.env`, `.venv`, `.venv_old`, `instance`, backups, and generated MLflow files from the
   source transfer. Preserve the `deploy/` directory and the `ml/` Python source files.

## 2. Create production secrets and configuration

From the project directory on the VPS:

```sh
cp deploy/vps.env.example .env
chmod 600 .env
```

Edit `.env` and replace all example values. Use separate random values for `DB_PASSWORD`,
`MYSQL_ROOT_PASSWORD`, `SECRET_KEY`, and `ML_SERVICE_API_KEY`. For example, generate a
secret with `openssl rand -hex 32` and paste it into the VPS `.env` locally. Set
`SITE_DOMAIN` to the DNS name you configured. Never commit or share the production `.env`.

Create the persistent upload/outbox directories and set ownership for the container's
unprivileged application user:

```sh
mkdir -p instance/uploads instance/outbox
sudo chown -R 10001:10001 instance/uploads instance/outbox
```

## 3. Back up and transfer existing data

On the current Windows computer, make a database backup:

```powershell
Set-Location 'C:\Users\hp\Downloads\AluminiConnect AIML\AluminiConnect'
.\.venv\Scripts\python.exe scripts\db_backup.py backup
```

The SQL file contains member email addresses and password hashes. Transfer it to the VPS
over SSH/SCP only. If profile photos must be retained, securely copy the contents of
`instance\uploads` to the VPS `instance/uploads` directory as well. Keep the backup private
and remove temporary copies after verifying the migration.

## 4. Start services, restore data, and train models

On the VPS, from the project directory:

```sh
docker compose up -d --build mysql
docker compose ps
```

After MySQL is healthy, restore the SQL backup into the new database. Replace the filename
with the securely transferred backup:

```sh
docker compose exec -T mysql sh -c 'exec mysql --user="$MYSQL_USER" --password="$MYSQL_PASSWORD" "$MYSQL_DATABASE"' < /secure/path/alumni-backup.sql
```

Start the ML service and website:

```sh
docker compose up -d --build ml web
```

Generate synthetic training data and train both models on the VPS. These commands do not
export or train on the live member database:

```sh
docker compose run --rm ml python -m ml.synth
docker compose run --rm ml python -m ml.train_career --no-app
docker compose run --rm ml python -m ml.train_mentor --no-app
docker compose restart ml
```

Then start Caddy:

```sh
docker compose up -d caddy
docker compose ps
```

The site should be available at `https://SITE_DOMAIN/`. The provider's public IP is not a
substitute for a configured domain and valid HTTPS certificate.

## 5. Verify before sharing

- Confirm `docker compose ps` shows MySQL healthy and the web, ML, and Caddy services up.
- Open the HTTPS domain and test sign-in, normal form submission, sign-out, and WebSocket
  notifications.
- Check `/admin/ml` and the student profile career-path card.
- Test profile-photo upload and, if configured, email verification/password reset.
- Change any demo/admin credentials, take a fresh backup, and verify a restore procedure.

The named Docker volumes retain MySQL records, MLflow metadata, trained artifacts, and
training data across container restarts. Profile uploads are kept under `instance/uploads`.
Use an off-site encrypted backup plan for the VPS; volumes alone are not backups.

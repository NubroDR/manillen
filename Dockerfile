FROM python:3.12.16-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_UID=999 \
    APP_GID=999

# Review R-22 (B9): the app runs as this user, the owner of the NAS volume
# (/volume1/manillen_data is 999:999). The entrypoint starts as root only to
# give older root-owned data files that owner, then drops to this user.
# setpriv uses the numbers, so an existing group or user 999 is fine too.
RUN (getent group "$APP_GID" >/dev/null || groupadd --gid "$APP_GID" manillen) \
    && (getent passwd "$APP_UID" >/dev/null || useradd --uid "$APP_UID" --gid "$APP_GID" \
       --no-create-home --home-dir /tmp --shell /usr/sbin/nologin manillen) \
    && setpriv --version

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py data_paths.py versioned_data.py manillen_functions.py score_functions.py reserve_assignments.py github_publish.py generate_static_snapshot.py ./
COPY diagnose_data.py repair_data.py data_versions.py ./
COPY manillen_core/ ./manillen_core/
COPY www/ ./www/
COPY data/ ./data-seed/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

EXPOSE 8000

# Docker and Portainer show "unhealthy" when the app stops answering.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=4)" || exit 1

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["shiny", "run", "--host", "0.0.0.0", "--port", "8000", "app.py"]

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY visiontrack/ /app/visiontrack/
RUN mkdir /sample && python -m visiontrack generate /tmp/scene --seed 2026 --frames 24 >/dev/null \
    && python -m visiontrack record-run /tmp/scene /sample/experiments.sqlite >/dev/null \
    && python -m visiontrack record-run /tmp/scene /sample/experiments.sqlite --max-distance 1 >/dev/null \
    && rm -rf /tmp/scene && chmod 444 /sample/experiments.sqlite
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 CMD ["python", "-c", "import json,urllib.request; assert json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/health',timeout=2))['status']=='ok'"]
ENTRYPOINT ["python", "-m", "visiontrack", "serve"]
CMD ["/sample/experiments.sqlite", "--container"]

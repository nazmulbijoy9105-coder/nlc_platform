# STAGE 1: builder
FROM python:3.11-slim-bookworm AS builder
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential gcc libffi-dev libssl-dev libpq-dev \
    libmagic1 libmagic-dev libpango-1.0-0 libpangoft2-1.0-0 \
    libharfbuzz0b libharfbuzz-icu0 libharfbuzz-subset0 libfontconfig1 libcairo2 \
    libgdk-pixbuf2.0-0 libxml2-dev libxslt1-dev shared-mime-info \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements-runtime.txt .
# requirements-runtime.txt contains only the pinned production dependency graph.
# Developer, test, migration-operator, and security-inventory tools stay out of
# the customer-facing image. Install binary wheels only; pip is temporary.
RUN pip install --upgrade "pip==24.0" && \
    pip install --no-cache-dir --no-deps --only-binary=:all: -r requirements-runtime.txt && \
    pip check && pip uninstall -y pip setuptools

# Defusedxml, py-serializable and CycloneDX are CI inventory-tool dependencies,
# not application runtime dependencies. Fail the image build if they re-enter.
RUN python - <<'PY'
import importlib.util

for module in ("defusedxml", "serializable", "cyclonedx", "boolean"):
    assert importlib.util.find_spec(module) is None, (
        f"CI-only module {module!r} leaked into the production runtime image"
    )
PY

# STAGE 2: runtime-base
FROM python:3.11-slim-bookworm AS runtime-base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=UTC \
    PLAYWRIGHT_BROWSERS_PATH="/ms-playwright" \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH="/app" \
    HOME="/tmp" \
    XDG_CACHE_HOME="/tmp/nlc_cache" \
    FONTCONFIG_PATH="/etc/fonts"

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates libatomic1 libpq5 libmagic1 libpango-1.0-0 libpangoft2-1.0-0 \
    libharfbuzz0b libharfbuzz-icu0 libfontconfig1 fontconfig \
    libcairo2 libgdk-pixbuf2.0-0 libxml2 libxslt1.1 \
    shared-mime-info fonts-liberation fonts-noto fonts-noto-core curl tzdata \
    && apt-get clean && rm -rf /var/lib/apt/lists/* && fc-cache -fv

COPY --from=builder /opt/venv /opt/venv

# Install only the pinned Playwright Chromium headless shell. The Playwright
# package pins its browser revision; --with-deps installs the required runtime
# libraries into this final shared base used by API and worker containers.
RUN python -m playwright install --with-deps --only-shell chromium && \
    rm -rf /var/lib/apt/lists/* && \
    chmod -R a+rX /ms-playwright && \
    fc-cache -fv

# Fail the production image build unless the exact Pillow payload contains the
# fixed bundled Brotli decoder and common library. Load common globally first
# so the decoder's private dependency resolves from pillow.libs.
RUN python - <<'PY'
import ctypes
import re
from pathlib import Path
import PIL

assert PIL.__version__ == "13.0.0", f"Unexpected Pillow version: {PIL.__version__}"
libdir = Path(PIL.__file__).resolve().parent.parent / "pillow.libs"
libraries = sorted(
    path for path in libdir.glob("libbrotli*")
    if "brotlidec" in path.name or "brotlicommon" in path.name
)
decoder = next((path for path in libraries if "brotlidec" in path.name), None)
common = next((path for path in libraries if "brotlicommon" in path.name), None)
assert decoder is not None, "Bundled Brotli decoder library missing"
assert common is not None, "Bundled Brotli common library missing"
for path in (decoder, common):
    match = re.search(r"\.so\.(\d+)\.(\d+)\.(\d+)$", path.name)
    assert match, f"Unversioned or unexpected bundled Brotli library: {path.name}"
    version = tuple(map(int, match.groups()))
    assert version >= (1, 2, 1), f"Vulnerable bundled Brotli library: {path.name}"
    print(f"Verified {path.name}: {version}")

ctypes.CDLL(str(common), mode=ctypes.RTLD_GLOBAL)
decoder_library = ctypes.CDLL(str(decoder))
decoder_library.BrotliDecoderVersion.restype = ctypes.c_uint32
encoded = decoder_library.BrotliDecoderVersion()
runtime_version = (encoded >> 24, (encoded >> 12) & 0xFFF, encoded & 0xFFF)
assert runtime_version >= (1, 2, 1), f"Loaded Brotli decoder is too old: {runtime_version}"
print(f"Verified loaded BrotliDecoderVersion: {runtime_version}")
PY

RUN groupadd --gid 1001 nlc && \
    useradd --uid 1001 --gid 1001 --no-create-home --shell /bin/sh nlc && \
    mkdir -p /tmp/nlc_cache/fontconfig && \
    chown -R nlc:nlc /tmp/nlc_cache && \
    chmod 700 /tmp/nlc_cache /tmp/nlc_cache/fontconfig

WORKDIR /app
RUN mkdir -p /app/static/fonts /app/templates/pdf /tmp/nlc_pdfs && \
    chown -R nlc:nlc /app /tmp/nlc_pdfs

COPY --chown=nlc:nlc . /app/
USER nlc

# Validate the actual non-root production runtime, including the Bengali font
# and a successful headless Chromium PDF before any image can be promoted.
RUN python - <<'PY'
import subprocess
from playwright.sync_api import sync_playwright

family = subprocess.check_output(
    ["fc-match", "-f", "%{family}", "Noto Sans Bengali"],
    text=True,
).strip()
assert "Noto Sans Bengali" in family, f"Bangla font unavailable: {family}"
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True, args=["--disable-dev-shm-usage"])
    try:
        page = browser.new_page()
        page.set_content(
            '<html lang="bn"><body style="font-family: Noto Sans Bengali">'
            '<p>বাংলাদেশ কোম্পানি আইন, ১৯৯৪</p></body></html>'
        )
        page.evaluate("() => document.fonts.ready.then(() => true)")
        pdf = page.pdf(format="A4", print_background=True, tagged=True)
        assert pdf.startswith(b"%PDF"), "Chromium did not return a PDF"
        assert len(pdf) > 1000, "Chromium returned an unexpectedly small PDF"
    finally:
        browser.close()
print(f"Chromium PDF smoke passed; Bangla font: {family}")
PY

# STAGE 3: worker
FROM runtime-base AS worker
CMD ["celery", "-A", "app.worker.celery_app", "worker", "--loglevel=info"]

# STAGE 4: beat
FROM runtime-base AS beat
CMD ["celery", "-A", "app.worker.celery_app", "beat", "--loglevel=info", "--scheduler", "redbeat.RedBeatScheduler"]

# STAGE 5: api — MUST BE LAST (Render default target)
FROM runtime-base AS api
# Render injects PORT (default 10000). Keep the local fallback aligned.
ENV PORT=10000
ENV FORWARDED_ALLOW_IPS="127.0.0.1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD curl -fsS "http://127.0.0.1:${PORT:-10000}/api/v1/health/live" || exit 1

# Schema changes are applied by the CI-gated migration step before Render deploy.
# The API container never receives the privileged migration credential.
# Honour X-Forwarded-For only from TCP peers in FORWARDED_ALLOW_IPS (the
# platform's private/loopback proxy hop). The rightmost entry outside that list
# is the client; caller-supplied leading entries cannot choose the limit key (F-02).
# Never set FORWARDED_ALLOW_IPS to "*". Add public edge-proxy ranges to the list
# if Render's X-Forwarded-For carries them after the client address.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-10000}\" --proxy-headers --forwarded-allow-ips \"${FORWARDED_ALLOW_IPS:-127.0.0.1}\""]

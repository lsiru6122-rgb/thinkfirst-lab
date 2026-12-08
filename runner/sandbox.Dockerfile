FROM python:3.11-slim-bookworm

RUN ldconfig -p | grep -F libseccomp.so.2
WORKDIR /opt/thinkfirst
COPY --chmod=0444 runner/sandbox_worker.py /opt/thinkfirst/worker.py
USER 65532:65532
ENTRYPOINT ["python", "-I", "-B", "-S", "/opt/thinkfirst/worker.py"]

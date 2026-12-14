FROM python:3.12-slim
RUN pip install --no-cache-dir numpy scipy
WORKDIR /kit
COPY . /kit
CMD ["bash", "verify_all.sh"]

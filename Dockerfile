FROM python:3.12-slim-trixie AS engines
WORKDIR /build
ADD --checksum=sha256:d9ed5fb891226cceaad2bdcd28e9010fa211b2fced246bc283d4a3053dc4ca67 https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1257-9496c7b/sd-master-9496c7b-bin-Linux-Ubuntu-24.04-x86_64.zip sd.zip
ADD --checksum=sha256:019514439e3397a7c83686c3529132bfe75787e6fd9893214a1416b84763f045 https://github.com/ggml-org/llama.cpp/releases/download/b13435/llama-b13435-bin-ubuntu-x64.tar.gz llama.tar.gz
RUN mkdir -p /opt/llama /opt/sd && tar -xzf llama.tar.gz --strip-components=1 -C /opt/llama \
    && python -m zipfile -e sd.zip unpack \
    && find unpack -type f \( -name sd-cli -o -name '*.so*' \) -exec cp {} /opt/sd/ \; \
    && chmod +x /opt/sd/sd-cli && ls /opt/sd /opt/llama

FROM python:3.12-slim-trixie AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=engines /opt/ /opt/
RUN LD_LIBRARY_PATH=/opt/sd /opt/sd/sd-cli --help > /dev/null && LD_LIBRARY_PATH=/opt/llama /opt/llama/llama-server --version
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM runtime AS chat
COPY app/chat_model.py /srv/chat_model.py
ENTRYPOINT ["python", "/srv/chat_model.py"]

FROM runtime AS vision
RUN pip install --no-cache-dir opencv-python-headless==4.12.0.88 numpy==2.2.6
ADD --chmod=644 --checksum=sha256:8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4 https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/face_detection_yunet_2023mar.onnx /opt/yunet.onnx
ADD --chmod=644 --checksum=sha256:c83b8120c50ccbd4c4f96edf53141bdd566ebb8f8e9227e415326aa1b1aba958 https://raw.githubusercontent.com/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/LICENSE /opt/YUNET-LICENSE
RUN python -c "import cv2; cv2.FaceDetectorYN.create('/opt/yunet.onnx', '', (320,320))"

FROM vision AS setup
COPY scripts/models.py scripts/fuse.py app/chat_model.py /setup/
CMD ["python", "/setup/models.py"]

FROM vision AS app
COPY app app
COPY ui ui
EXPOSE 8000
USER 10001:10001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

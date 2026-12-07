# 심사자가 그대로 실행할 수 있는 고정 환경.
#   docker build -t nara-discovery .
#   docker run --rm -v "$PWD/results:/app/results" nara-discovery
# 실데이터 수집까지 하려면 키를 주입한다.
#   docker run --rm -e NARA_API_KEY="$NARA_API_KEY" -v "$PWD/results:/app/results" nara-discovery

FROM python:3.12-slim

# 한글 그림 라벨용 폰트. 없으면 make_figures.py 가 영문 라벨로 자동 전환된다.
RUN apt-get update && apt-get install -y --no-install-recommends \
        fonts-noto-cjk graphviz git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV MPLBACKEND=Agg \
    PYTHONUNBUFFERED=1

CMD ["snakemake", "-c4"]
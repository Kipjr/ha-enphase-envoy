FROM ghcr.io/home-assistant/base:latest

RUN apk add --no-cache python3 py3-requests py3-pip

COPY run.sh /
COPY envoy_data.py /

RUN chmod a+x /run.sh

CMD ["/run.sh"]

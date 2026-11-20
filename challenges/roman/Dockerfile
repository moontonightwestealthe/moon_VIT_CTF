FROM roman-challenge:latest

COPY use_instance_flag.py /tmp/use_instance_flag.py
RUN python /tmp/use_instance_flag.py && rm /tmp/use_instance_flag.py

USER 65534:65534

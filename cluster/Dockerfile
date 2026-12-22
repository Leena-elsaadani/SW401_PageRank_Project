FROM eclipse-temurin:11-jdk-noble
RUN apt-get update && apt-get install -y --no-install-recommends g++ python3 curl procps && rm -rf /var/lib/apt/lists/*
COPY hadoop-3.4.2.tar.gz /tmp/hadoop-3.4.2.tar.gz
RUN tar -xz -C /opt -f /tmp/hadoop-3.4.2.tar.gz && mv /opt/hadoop-3.4.2 /opt/hadoop && rm /tmp/hadoop-3.4.2.tar.gz
ENV HADOOP_HOME=/opt/hadoop HADOOP_COMMON_HOME=/opt/hadoop HADOOP_HDFS_HOME=/opt/hadoop \
    HADOOP_MAPRED_HOME=/opt/hadoop HADOOP_YARN_HOME=/opt/hadoop HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop \
    PATH=/opt/hadoop/bin:/opt/hadoop/sbin:/opt/java/openjdk/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    STREAMING_JAR=/opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.4.2.jar
COPY conf/ /opt/hadoop/etc/hadoop/
RUN echo "export JAVA_HOME=/opt/java/openjdk" >> /opt/hadoop/etc/hadoop/hadoop-env.sh
WORKDIR /workspace

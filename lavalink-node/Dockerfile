FROM ghcr.io/lavalink-devs/lavalink:4-alpine

# Keep the JVM heap within Render's 512 MB free-instance memory limit.
ENV JAVA_TOOL_OPTIONS="-Xms64m -Xmx320m"
ENV SERVER_ADDRESS="0.0.0.0"
ENV SERVER_PORT="2333"

COPY application.yml /opt/Lavalink/application.yml

EXPOSE 2333

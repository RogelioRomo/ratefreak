FROM mcr.microsoft.com/dotnet/sdk:10.0.405-noble@sha256:aff8e56307cc2389d1b07d60a2d9512402361d445be6e24630e1edf89ae50bcd AS build
WORKDIR /src
RUN apt-get update && apt-get install -y --no-install-recommends python3 && rm -rf /var/lib/apt/lists/*
COPY Directory.Build.props Directory.Build.targets VERSION global.json RateFreak.sln ./
ARG RATEFREAK_REVISION=unknown
ARG RATEFREAK_OFFICIAL=false
ENV RateFreakRevision=$RATEFREAK_REVISION RateFreakOfficial=$RATEFREAK_OFFICIAL
COPY src ./src
RUN dotnet restore src/RateFreak.Api/RateFreak.Api.csproj
RUN dotnet publish src/RateFreak.Api/RateFreak.Api.csproj -c Release --no-restore -o /out /p:UseAppHost=false /p:RateFreakRevision=$RATEFREAK_REVISION /p:RateFreakOfficial=$RATEFREAK_OFFICIAL
COPY LICENSE ./LICENSE
COPY deploy/compliance ./deploy/compliance
RUN python3 deploy/compliance/notices.py nuget /root/.nuget/packages /notices --assets src/RateFreak.Api/obj/project.assets.json --supplements deploy/compliance/supplements --project-license LICENSE --evidence deploy/compliance/native --check

FROM mcr.microsoft.com/dotnet/aspnet:10.0.16-noble@sha256:e4f02c02f087efd118ac2d279306df7ef2c686945dd9e42e53a5666564830cd7 AS runtime
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends python3 curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /out/ ./
COPY --from=build /notices/ /app/notices/
COPY deploy/self-host/entrypoint.py /app/entrypoint.py
ENV ASPNETCORE_URLS=http://+:8080 ASPNETCORE_ENVIRONMENT=Production DOTNET_ENVIRONMENT=Production
COPY deploy/compliance/runtime_evidence.py /app/runtime_evidence.py
COPY deploy/compliance/runtime-supplements/sources.json /app/runtime-supplements/sources.json
COPY deploy/compliance/runtime-supplements/DOTNET-REDISTRIBUTION-NOTICES.txt deploy/compliance/runtime-supplements/SKIA-REDISTRIBUTION-NOTICES.txt /app/runtime-supplements/
RUN python3 /app/runtime_evidence.py /app/notices/runtime --image-family api
ARG RATEFREAK_VERSION
ARG RATEFREAK_REVISION=unknown
LABEL org.opencontainers.image.version=$RATEFREAK_VERSION org.opencontainers.image.revision=$RATEFREAK_REVISION org.opencontainers.image.source="https://github.com/RogelioRomo/ratefreak"
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["python3", "/app/entrypoint.py", "api"]

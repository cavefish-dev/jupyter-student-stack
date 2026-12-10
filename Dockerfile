# Jupyter Student Stack: one image per language plus a full image.
#
#   docker build --target full -t jupyter-student-stack .        (default: full)
#   docker build --target java -t jupyter-student-stack:java .
#
# Targets: base/python, java, javascript, c, sql, asm, dotnet, full.
# Every image includes Python and Bash; each language image adds one kernel.
#
# Size rule: fix permissions in the same RUN that installs the files. A
# separate chown/fix-permissions layer stores a second copy of every file.

ARG BASE_IMAGE=quay.io/jupyter/minimal-notebook:latest

# ---------------------------------------------------------------------------
# jdk: build stage only. jlink a JDK with just the modules students and the
# JJava kernel need (~1/3 the size of the full JDK; java, javac, jshell work)
# ---------------------------------------------------------------------------
FROM ${BASE_IMAGE} AS jdk
USER root
RUN apt-get update && \
    apt-get install -y --no-install-recommends openjdk-21-jdk-headless binutils && \
    jlink \
        --add-modules java.se,jdk.jshell,jdk.compiler,jdk.jdi,jdk.jdwp.agent,jdk.zipfs,jdk.unsupported,jdk.localedata,jdk.crypto.ec,jdk.charsets,jdk.httpserver \
        --strip-debug --no-man-pages --no-header-files --compress=zip-6 \
        --output /opt/java

# ---------------------------------------------------------------------------
# csharp-host: build stage only. The C# kernel's host app is portable .NET code,
# so it's built once on the build machine for every architecture.
# dotnet-runtime: build stage only, the .NET runtime it runs on.
# ---------------------------------------------------------------------------
FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS csharp-host
COPY kernels/dotnet/csharp-host/ /src/
RUN dotnet publish /src -c Release -o /opt/csharp-host

FROM mcr.microsoft.com/dotnet/runtime:10.0 AS dotnet-runtime

# ---------------------------------------------------------------------------
# powershell-terminal: build stage only. The JupyterLab extension that puts a
# PowerShell terminal in the launcher (plain JavaScript once built).
# ---------------------------------------------------------------------------
FROM --platform=$BUILDPLATFORM ${BASE_IMAGE} AS powershell-terminal
RUN mamba install -y -c conda-forge nodejs && mamba clean -afy
COPY --chown=${NB_UID}:${NB_GID} kernels/dotnet/powershell-terminal/ /tmp/powershell-terminal/
WORKDIR /tmp/powershell-terminal
RUN npm install --no-audit --no-fund && npm run build

# ---------------------------------------------------------------------------
# base: Python + Bash kernels, extensions, language server support
# ---------------------------------------------------------------------------
FROM ${BASE_IMAGE} AS base

# Installed as the notebook user into ${CONDA_DIR} (the docker-stacks way).
# Node.js comes from conda-forge: ~100 MB instead of ~285 MB from apt. npm is
# updated on its own, so its security fixes don't wait for a new Node.js build.
# Language servers: Python, Bash, and Markdown (docker/lsp/markdown-language-server).
RUN --mount=type=bind,source=docker/lsp/markdown-language-server,target=/tmp/markdown-language-server \
    mamba install -y -c conda-forge nodejs && \
    mamba clean -afy && \
    pip install --no-cache-dir \
        nbgrader \
        nbgitpuller \
        jupyter-resource-usage \
        variable_inspector \
        jupyterlab_rise \
        jupyterlab-language-pack-es-ES \
        jupyterlab-lsp \
        python-lsp-server \
        bash_kernel && \
    python -m bash_kernel.install --sys-prefix && \
    npm install -g --prefix "${CONDA_DIR}" npm@latest && \
    npm install -g --prefix "${CONDA_DIR}" bash-language-server && \
    npm pack /tmp/markdown-language-server --pack-destination /tmp && \
    npm install -g --prefix "${CONDA_DIR}" /tmp/jss-markdown-language-server-*.tgz && \
    rm /tmp/jss-markdown-language-server-*.tgz && \
    npm cache clean --force && \
    rm -rf "/home/${NB_USER}/.npm" "/home/${NB_USER}/.cache" && \
    fix-permissions "${CONDA_DIR}" && \
    fix-permissions "/home/${NB_USER}"
COPY docker/jupyter_server_config.d/ ${CONDA_DIR}/etc/jupyter/jupyter_server_config.d/

# Example notebooks: each image copies its own into /opt/examples (last layer,
# so editing a notebook doesn't rebuild the kernels); refreshed into ~/examples on every start
COPY docker/before-notebook.d/10-examples.sh /usr/local/bin/before-notebook.d/10-examples.sh

COPY --chown=${NB_UID}:${NB_GID} jupyter_server_config.py /home/${NB_USER}/.jupyter/jupyter_server_config.py

# ---------------------------------------------------------------------------
# One image per language
# ---------------------------------------------------------------------------
FROM base AS python
COPY examples/README.md examples/00-linux-bash-basics.ipynb examples/01-python-basics.ipynb /opt/examples/

FROM base AS java
COPY --from=jdk /opt/java /opt/java
ENV JAVA_HOME=/opt/java \
    PATH="/opt/java/bin:${PATH}"
USER root
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    bash /tmp/install/java.sh && bash /tmp/install/cleanup.sh
COPY examples/README.md examples/00-linux-bash-basics.ipynb examples/01-python-basics.ipynb examples/02-java-basics.ipynb /opt/examples/
USER ${NB_UID}

FROM base AS javascript
USER root
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    bash /tmp/install/javascript.sh && bash /tmp/install/cleanup.sh
COPY examples/README.md examples/00-linux-bash-basics.ipynb examples/01-python-basics.ipynb examples/03-javascript-basics.ipynb /opt/examples/
USER ${NB_UID}

FROM base AS c
USER root
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    bash /tmp/install/c.sh && bash /tmp/install/cleanup.sh
COPY examples/README.md examples/00-linux-bash-basics.ipynb examples/01-python-basics.ipynb examples/04-c-basics.ipynb /opt/examples/
USER ${NB_UID}

FROM base AS sql
USER root
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    --mount=type=bind,source=docker/lsp/sql-language-server,target=/tmp/sql-language-server \
    bash /tmp/install/sql.sh && bash /tmp/install/cleanup.sh
COPY examples/README.md examples/00-linux-bash-basics.ipynb examples/01-python-basics.ipynb examples/05-sql-basics.ipynb /opt/examples/
USER ${NB_UID}

FROM base AS asm
USER root
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    --mount=type=bind,source=kernels/asm,target=/tmp/asm-kernel,rw \
    bash /tmp/install/asm.sh && bash /tmp/install/cleanup.sh
COPY examples/README.md examples/00-linux-bash-basics.ipynb examples/01-python-basics.ipynb examples/06-assembly-basics.ipynb /opt/examples/
USER ${NB_UID}

FROM base AS dotnet
COPY --from=dotnet-runtime /usr/share/dotnet /opt/dotnet
COPY --from=csharp-host /opt/csharp-host /opt/csharp-host
COPY --from=powershell-terminal /tmp/powershell-terminal/dist ${CONDA_DIR}/share/jupyter/labextensions/jss-powershell-terminal
ENV POWERSHELL_TELEMETRY_OPTOUT=1 \
    POWERSHELL_UPDATECHECK=Off \
    DOTNET_CLI_TELEMETRY_OPTOUT=1
USER root
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    --mount=type=bind,source=kernels/dotnet,target=/tmp/dotnet-kernels,rw \
    bash /tmp/install/dotnet.sh && bash /tmp/install/cleanup.sh
COPY examples/README.md examples/00-linux-bash-basics.ipynb examples/01-python-basics.ipynb examples/07-csharp-basics.ipynb examples/08-powershell-basics.ipynb /opt/examples/
USER ${NB_UID}

# ---------------------------------------------------------------------------
# full: every kernel and every example (default target)
# ---------------------------------------------------------------------------
FROM base AS full
COPY --from=jdk /opt/java /opt/java
COPY --from=dotnet-runtime /usr/share/dotnet /opt/dotnet
COPY --from=csharp-host /opt/csharp-host /opt/csharp-host
COPY --from=powershell-terminal /tmp/powershell-terminal/dist ${CONDA_DIR}/share/jupyter/labextensions/jss-powershell-terminal
ENV JAVA_HOME=/opt/java \
    PATH="/opt/java/bin:${PATH}" \
    POWERSHELL_TELEMETRY_OPTOUT=1 \
    POWERSHELL_UPDATECHECK=Off \
    DOTNET_CLI_TELEMETRY_OPTOUT=1
USER root
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    bash /tmp/install/java.sh && bash /tmp/install/cleanup.sh
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    bash /tmp/install/javascript.sh && bash /tmp/install/cleanup.sh
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    bash /tmp/install/c.sh && bash /tmp/install/cleanup.sh
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    --mount=type=bind,source=docker/lsp/sql-language-server,target=/tmp/sql-language-server \
    bash /tmp/install/sql.sh && bash /tmp/install/cleanup.sh
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    --mount=type=bind,source=kernels/asm,target=/tmp/asm-kernel,rw \
    bash /tmp/install/asm.sh && bash /tmp/install/cleanup.sh
RUN --mount=type=bind,source=docker/install,target=/tmp/install \
    --mount=type=bind,source=kernels/dotnet,target=/tmp/dotnet-kernels,rw \
    bash /tmp/install/dotnet.sh && bash /tmp/install/cleanup.sh
COPY examples/ /opt/examples/
USER ${NB_UID}

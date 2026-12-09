# ---------------------------------------------------------------------------
# Stage 1: build llvm-bolt from a pinned LLVM mainline commit with the
#          Hot Dispatch Replication pass applied on top.
#
#   Build time : ~40-70 min on 8 cores (Release, X86 only, no clang)
#   Peak RAM   : ~4 GiB (ninja is limited to 4 jobs on purpose)
# ---------------------------------------------------------------------------
FROM ubuntu:24.04 AS builder

ARG LLVM_COMMIT=88658a4729f40f3b3bfb86d87d9d460e5098d510
ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake ninja-build git ca-certificates curl \
        zlib1g-dev libzstd-dev libedit-dev libncurses-dev python3 \
    && rm -rf /var/lib/apt/lists/*

# Fetch exactly the pinned commit as a tarball (no git-fetch-by-SHA quirk).
RUN curl -fsSL -o /tmp/llvm.tar.gz \
        "https://github.com/llvm/llvm-project/archive/${LLVM_COMMIT}.tar.gz" \
 && mkdir -p /src \
 && tar -xzf /tmp/llvm.tar.gz -C /src --strip-components=1 \
 && rm -f /tmp/llvm.tar.gz \
 && test -f /src/llvm/CMakeLists.txt

COPY patch/hot-dispatch-replication.patch /tmp/pass.patch
RUN cd /src && git apply --stat /tmp/pass.patch && git apply /tmp/pass.patch

RUN cmake -G Ninja -S /src/llvm -B /build \
        -DCMAKE_BUILD_TYPE=Release \
        -DLLVM_ENABLE_ASSERTIONS=OFF \
        -DLLVM_TARGETS_TO_BUILD=X86 \
        -DLLVM_ENABLE_PROJECTS=bolt \
        -DLLVM_INCLUDE_TESTS=OFF \
        -DLLVM_INCLUDE_BENCHMARKS=OFF \
        -DLLVM_INCLUDE_EXAMPLES=OFF \
        -DLLVM_ENABLE_ZLIB=ON -DLLVM_ENABLE_ZSTD=ON \
 && ninja -C /build -j 4 llvm-bolt

# Fail the build loudly if the pass is not present in the produced binary.
RUN /build/bin/llvm-bolt --help 2>&1 | grep -q "replicate-hot-dispatch" \
 && /build/bin/llvm-bolt --version | head -3

# ---------------------------------------------------------------------------
# Stage 2: runtime image - llvm-bolt + workloads + one-click scripts.
#
#   docker build -f docker/Dockerfile -t bolt-hdr .
#   docker run --rm -v "$PWD/work:/work" bolt-hdr \
#       bash /opt/scripts/run_all.sh /work
# ---------------------------------------------------------------------------
FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        clang-18 gcc g++ make binutils python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /build/bin/llvm-bolt /opt/bolt/bin/llvm-bolt
# llvm-bolt locates its runtime libraries at <exe>/../lib, so they must ship
# next to the binary (instrumentation and hugify, respectively).
COPY --from=builder /build/lib/libbolt_rt_instr.a /opt/bolt/lib/libbolt_rt_instr.a
COPY --from=builder /build/lib/libbolt_rt_hugify.a /opt/bolt/lib/libbolt_rt_hugify.a
COPY bench/ /opt/bench/
COPY scripts/ /opt/scripts/
COPY docs/ /opt/docs/
COPY patch/ /opt/patch/
COPY README.md /opt/README.md

ENV BOLT=/opt/bolt/bin/llvm-bolt \
    BENCH=/opt/bench \
    WORK=/work

RUN mkdir -p /work && chmod +x /opt/scripts/*.sh /opt/scripts/*.py

# Build-time smoke test: compile -> instrument -> profile -> optimise.  This
# catches a missing runtime library or a pass that failed to build, instead of
# failing later inside the user's first run.
RUN cd /tmp \
 && clang-18 -O2 -g -fno-pie -no-pie -fcf-protection=none -Wl,-q \
        -o vm /opt/bench/vm_dispatch.c \
 && /opt/bolt/bin/llvm-bolt vm -o vm.inst -instrument > /dev/null \
 && rm -f /tmp/prof.fdata && ./vm.inst 3000 > /dev/null \
 && cp /tmp/prof.fdata vm.fdata \
 && /opt/bolt/bin/llvm-bolt vm -o vm.hdr -data=vm.fdata -replicate-hot-dispatch \
        -reorder-blocks=ext-tsp -split-functions 2>&1 | grep "replicate-hot-dispatch:" \
 && rm -f /tmp/vm /tmp/vm.inst /tmp/vm.hdr /tmp/vm.fdata /tmp/prof.fdata

WORKDIR /work
CMD ["bash"]

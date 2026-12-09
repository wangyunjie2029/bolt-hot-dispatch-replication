# Docker 使用说明

镜像内含：`llvm-bolt`（带 `-replicate-hot-dispatch`）、三组测试负载、一键复现脚本、设计文档。

## 0. 直接拉取（免构建）

```bash
docker pull yunjiewang2029/bolt-hdr:latest
```

镜像已包含 llvm-bolt（含 HDR）、三组负载与全部脚本；构建过程的冒烟测试已在镜像构建时通过。
两个标签 `:latest` 与 `:llvm-88658a4` 指向同一 digest。

## 1. 从源码构建

```bash
# 在仓库根目录执行
docker build -f docker/Dockerfile -t bolt-hdr .
```

- 构建时间：实测约 55 分钟（8 核 16 线程，`ninja -j 4` 限制内存）；首次构建需下载约 200 MB LLVM 源码
- 峰值内存：约 4 GiB
- 网络：需要能访问 github.com（拉取固定 commit）
- 构建末尾会自动校验 `llvm-bolt --help` 中是否存在 `replicate-hot-dispatch`，缺失则构建失败

## 2. 一键复现

```bash
mkdir -p work
docker run --rm -v "$PWD/work:/work" bolt-hdr \
    bash /opt/scripts/run_all.sh /work
```

脚本会依次完成：编译三组负载 → BOLT 插桩采集 profile → 生成 `orig / bolt / bolt+hdr`
三个版本 → 交错随机顺序测量 → 结果写入 `/work/*.json`。

输出样例：

```
==> vm_dispatch
BOLT-INFO: replicate-hot-dispatch: replicated 8 blocks in 1 functions, added 100 bytes, removed 59000000 dynamically executed taken branches
==> sqlite (scan mix, VDBE bound)
BOLT-INFO: replicate-hot-dispatch: replicated 16 blocks in 1 functions, added 192 bytes, removed 4715072 dynamically executed taken branches
==> flat kernel (control: no dispatch, pass must not fire)
BOLT-INFO: replicate-hot-dispatch: replicated 0 blocks in 0 functions, added 0 bytes, removed 0 dynamically executed taken branches
...
variant            median(s)    min(s)     stdev       speedup vs orig
orig                  0.5655    0.5449    0.0238                1.000x
bolt                  0.4978    0.4722    0.0183                1.136x
bolt+hdr              0.4838    0.4640    0.0149                1.169x
```

耗时：约 8 分钟（三组负载 × 17 轮，不含镜像构建；实测 7 分 42 秒）。

## 3. 只跑冒烟测试

```bash
docker run --rm bolt-hdr bash -lc \
  'clang-18 -O2 -g -fno-pie -no-pie -fcf-protection=none -Wl,-q \
     -o /tmp/vm /opt/bench/vm_dispatch.c && \
   $BOLT /tmp/vm -o /tmp/vm.inst -instrument && /tmp/vm.inst 2000 && \
   cp /tmp/prof.fdata /tmp/vm.fdata && \
   $BOLT /tmp/vm -o /tmp/vm.hdr -data=/tmp/vm.fdata -replicate-hot-dispatch'
```

最后一行应打印 `replicate-hot-dispatch: replicated N blocks ...`（N > 0）。

## 4. 注意事项

- 负载必须用 `-Wl,-q -fno-pie -no-pie -fcf-protection=none` 编译，原因见设计文档 4.1：
  - `-Wl,-q`：保留重定位，否则 BOLT 拒绝插桩；
  - `-fno-pie -no-pie`：PIE 下跳转表基址会被提出循环，BOLT 无法回溯，函数被判 non-simple；
  - `-fcf-protection=none`：去掉 `notoc`/`notrack` 前缀对间接跳转识别的干扰。
- 如果只想验证优化开关，可直接对任意符合条件的 ELF 执行：
  `llvm-bolt <bin> -data=<fdata> -replicate-hot-dispatch -o <out>`

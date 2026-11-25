#!/bin/sh
# Read-only inventory. No sudo, installations, restarts, pruning, or workload changes.
set -u
printf '\nHost and CPU\n'
uname -a
getconf _NPROCESSORS_ONLN
uptime
printf '\nMemory\n'
free -m
printf '\nFilesystem space and inodes\n'
df -h / /var/lib/docker 2>/dev/null || df -h /
df -i /
printf '\nLargest resident processes (no command arguments)\n'
ps -eo pid,comm,pcpu,pmem,rss --sort=-rss | head -16
printf '\nContainer resource limits, if present\n'
for path in /sys/fs/cgroup/memory.max /sys/fs/cgroup/cpu.max; do
    if [ -r "$path" ]; then printf '%s: ' "$path"; cat "$path"; fi
done
if command -v docker >/dev/null 2>&1; then
    printf '\nDocker usage (read-only; permission failures are harmless)\n'
    docker system df 2>/dev/null || true
    docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' 2>/dev/null || true
    docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}' 2>/dev/null || true
fi
printf '\nListening TCP ports\n'
ss -lnt 2>/dev/null || true

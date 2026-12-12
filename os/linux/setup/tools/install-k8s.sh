#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_arch x86_64 || exit 1
require_commands curl || exit 1

if command -v minikube >/dev/null 2>&1; then
  minikube version
fi
MINIKUBE="$HOME/.local/bin/minikube"
curl --progress-bar -L https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64 -o "$MINIKUBE"
chmod +x "$MINIKUBE"
minikube version

if command -v kubectl >/dev/null 2>&1; then
  kubectl version
fi
KUBECTL="$HOME/.local/bin/kubectl"
curl --progress-bar -L "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" -o "$KUBECTL"
chmod +x "$KUBECTL"
kubectl version

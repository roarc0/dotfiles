#!/usr/bin/env bash

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_commands go git || exit 1

go_install() {
  printf "\033[31mInstalling %s\033[0m\n" "$1"
  if ! go install "$1"; then
    echo "Failed to install $1"
  fi
}

packages=(
  github.com/boyter/scc@latest
  gotest.tools/gotestsum@latest
  github.com/yorukot/superfile@latest
  github.com/bruceadowns/gfdupes@latest
  github.com/zcong1993/gist@latest
  github.com/a8m/tree/cmd/tree@latest
  golang.org/x/tools/cmd/deadcode@latest
  go.uber.org/mock/mockgen@latest
  github.com/vektra/mockery/v2@latest
  github.com/bykof/go-plantuml@latest
  github.com/jfeliu007/goplantuml/cmd/goplantuml@latest
  github.com/hherman1/gq@latest
  github.com/square/certstrap@latest
  github.com/knipferrc/branch-cleaner@latest
  github.com/air-verse/air@latest
  github.com/a-h/templ/cmd/templ@latest
  github.com/antonmedv/fx@latest
  github.com/swaggo/swag/cmd/swag@latest
  github.com/pressly/goose/v3/cmd/goose@latest
  github.com/derailed/k9s@latest
  github.com/stern/stern@latest
  github.com/jesseduffield/lazydocker@latest
  github.com/kubernetes/kompose@latest
  github.com/bitnami-labs/sealed-secrets/cmd/kubeseal@main
  github.com/uudashr/gopkgs/v2/cmd/gopkgs@latest
  github.com/ramya-rao-a/go-outline@latest
  github.com/cweill/gotests/gotests@latest
  github.com/fatih/gomodifytags@latest
  github.com/josharian/impl@latest
  github.com/haya14busa/goplay/cmd/goplay@latest
  github.com/go-delve/delve/cmd/dlv@latest
  golang.org/x/tools/cmd/godoc@master
  golang.org/x/tools/gopls@latest
  golang.org/x/lint/golint@latest
  honnef.co/go/tools/cmd/staticcheck@latest
  github.com/googleapis/api-linter/cmd/api-linter@latest
  github.com/yoheimuta/protolint/cmd/protolint@latest
  github.com/bufbuild/buf/cmd/buf@latest
  google.golang.org/protobuf/cmd/protoc-gen-go@latest
  github.com/infobloxopen/protoc-gen-gorm@latest
  google.golang.org/grpc/cmd/protoc-gen-go-grpc@latest
  github.com/grpc-ecosystem/grpc-gateway/v2/protoc-gen-grpc-gateway@latest
  github.com/grpc-ecosystem/grpc-gateway/v2/protoc-gen-openapiv2@latest
  github.com/grpc-ecosystem/grpc-health-probe@latest
  github.com/fullstorydev/grpcurl/cmd/grpcurl@latest
  github.com/fullstorydev/grpcui/cmd/grpcui@latest
  github.com/swaggo/swag/cmd/swag@latest
  github.com/gohugoio/hugo@latest
  github.com/ipfs/kubo/cmd/ipfs@latest
  github.com/nsf/gocode@latest
  mvdan.cc/gofumpt@latest
  github.com/incu6us/goimports-reviser/v3@latest
  github.com/segmentio/golines@latest
  github.com/jesseduffield/lazygit@latest
  github.com/junegunn/fzf@latest
  github.com/digitalocean/gta/cmd/gta@latest
  github.com/spf13/cobra-cli@latest
  github.com/CircleCI-Public/circleci-cli@latest
  github.com/runreveal/chdump/cmd/chdump@latest
)
#tailscale.com/cmd/tailscale@latest
#tailscale.com/cmd/tailscaled@latest
#github.com/docker/docker/client@latest
#github.com/open-policy-agent/opa@latest

for package in "${packages[@]}"; do
  go_install $package
done

go install -tags 'postgres' github.com/golang-migrate/migrate/v4/cmd/migrate@latest

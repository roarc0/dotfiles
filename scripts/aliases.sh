alias ...='cd ../..'
alias ..='cd ..'
alias mkdir='mkdir -p'
alias rm='rm -i'
alias cp='cp -i'
alias mv='mv -i'
alias e='$EDITOR'
alias v='$VISUAL'
alias l='ls -CF'
alias h='history'
alias j='jobs -l'
alias which='type -a'
alias path='echo -e ${PATH//:/\\n}'
alias shell='echo -e ${SHELL}'
alias grep='grep --color=auto'
alias fgrep='fgrep --color=auto'
alias egrep='egrep --color=auto'
alias tl="tail -f"
alias du='du -kh'
alias millis='date +%s%3N'
alias gitignore-sort='sort -u .gitignore -o .gitignore'

# Platform-aware aliases
case "${OSTYPE:-$(uname -s)}" in
    darwin*|Darwin*)
        alias ls='ls -G'
        alias ll='ls -lahFG'
        alias df='df -kh'
        alias mtop="ps -eo pmem,rss,comm | sort -nr | sed 1d | head -10"
        alias ctop="ps -eo pcpu,comm | sort -nr | sed 1d | head -10"
        ;;
    *)
        alias ls='ls --color=always'
        alias ll='ls -lahF --color=always'
        alias df='df -kTh'
        alias mtop="ps --no-header -eo pmem,size,vsize,comm | sort -nr | sed 10q"
        alias ctop="ps --no-header -eo pcpu,comm | sort -nr | sed 10q"
        alias memrss='while read command percent rss; do if [[ "${command}" != "COMMAND" ]]; then rss="$(bc <<< "scale=2;${rss}/1024")"; fi; printf "%-26s%-8s%s\n" "${command}" "${percent}" "${rss}"; done < <(ps -A --sort -rss -o comm,pmem,rss | head -n 11)'
        ;;
esac

if [ -x "$HOME/.local/antigravity/antigravity" ]; then
	alias antigravity='$HOME/.local/antigravity/antigravity'
fi

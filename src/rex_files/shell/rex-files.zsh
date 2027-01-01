# rex-files integration for zsh. Load it from ~/.zshrc:
#
#   [[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
#
# - A new Rex tab or window gets a file tree on its left (splits do not).
# - After a restart, Rex restores the layout but starts a plain shell in every
#   pane; a pane labelled "rex-files" turns back into a tree, and a leftover
#   "rex-files-preview" pane closes.
#
# Set REX_FILES_AUTO=0 to turn both off. Shells started by AI coding agents
# (CLAUDECODE is set) and shells without a terminal are left alone.

if [[ -o interactive && -t 1 && -n $REX_BLOCK && -z $CLAUDECODE && ${REX_FILES_AUTO:-1} != 0 ]] \
    && (( $+commands[rex] && $+commands[rex-files] )); then
  case $(rex block inspect "$REX_BLOCK" --json 2>/dev/null | grep -m1 '"label":') in
    *'"rex-files"'*)
      exec rex-files resume ;;
    *'"files"'*)  # the label up to 0.3.2, or a pane someone called "files"
      rex-files _adopt 2>/dev/null && exec rex-files resume ;;
    *'"rex-files-preview"'*)
      # Rex keeps a pane whose shell exits right away, so close it explicitly.
      rex block close "$REX_BLOCK"; exit ;;
  esac
  # Once per pane: `exec zsh` keeps the environment, so a reload does not reopen.
  if [[ $_REX_FILES_PANE != $REX_BLOCK ]]; then
    export _REX_FILES_PANE=$REX_BLOCK
    rex-files auto >/dev/null 2>&1 &!
  fi
fi

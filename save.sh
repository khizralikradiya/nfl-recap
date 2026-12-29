# Pushes this run's commit. If another job pushed first and both changed
# index.html, rebuild the page from the combined data instead of failing.
for try in 1 2 3; do
  if git pull --rebase; then
    git push && exit 0
  else
    if git diff --name-only --diff-filter=U | grep -qv '^index.html$'; then
      echo "Conflict in a file other than index.html - stopping"
      git rebase --abort
      exit 1
    fi
    echo "index.html conflict - rebuilding the page from the latest data"
    NBA_ONLY=1 python build_page.py
    git add -A
    GIT_EDITOR=true git rebase --continue && git push && exit 0
  fi
  sleep 15
done
echo "Couldn't push after 3 tries"
exit 1

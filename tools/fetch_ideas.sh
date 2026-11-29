#!/bin/sh
# Fetch the Discussions category "Ideas" for the site build (olp/site.py: ideas). Never fails the build: no ideas file
# just means the page shows none. Usage: tools/fetch_ideas.sh OWNER NAME OUT.json   (needs gh with a token: GH_TOKEN)
cd "$(dirname "$0")/.." || exit 0
cat=$(gh api graphql -F owner="$1" -F name="$2" -f query='query($owner:String!,$name:String!){repository(owner:$owner,name:$name){discussionCategory(slug:"ideas"){id}}}' --jq .data.repository.discussionCategory.id 2>/dev/null)
if [ -n "$cat" ] && gh api graphql -F owner="$1" -F name="$2" -F cat="$cat" -f query="$(cat tools/ideas.graphql)" > "$3.tmp" 2>/dev/null; then mv "$3.tmp" "$3"; else rm -f "$3.tmp"; echo "no ideas fetched" >&2; fi
exit 0

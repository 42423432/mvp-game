# 推送本仓库到 GitHub。
# 沙箱里 gh 自带的 git credential helper 需要管道，会报 "couldn't create signal pipe"，
# 所以这里直接用 gh 的登录态取一次性 token 放进 URL，不写入 .git/config。
$ErrorActionPreference = "Stop"
$token = (gh auth token).Trim()
$remote = "https://x-access-token:$token@github.com/42423432/mvp-game.git"
git push $remote "HEAD:main"

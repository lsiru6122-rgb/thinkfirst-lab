# 還原 Git 版本歷史與上傳私人 GitHub 倉庫

交付 ZIP 的 `ThinkFirst_Lab_Stage2_History.bundle` 保存 `main` 的完整祖先提交。第一階段 `ce384bc` 與第二階段 `fc30177` 都保有原始提交作者和內容。交付整理的提交記錄在同一分支，個人後續開發請使用自己的 Git 身分。

既有的 Windows 安裝可以在原資料夾接上團隊私人倉庫，日常更新由一鍵更新器完成。下文保留階段備份的歷史還原方式。 [現有安裝的 Git 增量更新](windows-update.md)

## 從 ZIP 還原

在自己的 Windows 電腦安裝 Git。把 ZIP 全部解壓縮後，於包含 `thinkfirst-lab` 與 bundle 的外層資料夾開啟 PowerShell。複製到一個尚不存在的資料夾，避免覆蓋已經在操作的專案。

```powershell
git clone --branch main .\ThinkFirst_Lab_Stage2_History.bundle .\ThinkFirst-Lab-Git
Set-Location .\ThinkFirst-Lab-Git
git fsck --full
git log --oneline --all
git status
```

`git log` 應能看到歷史兩筆階段提交和後續交付整理。這一份有 Git 歷史，供團隊開發。解壓即得的 `thinkfirst-lab` 可直接執行 Windows 腳本。

## 建立並推送 Private 倉庫

1. 在 GitHub 登入管理團隊專案的帳號。選 **New repository**，設定擁有者與名稱，例如 `thinkfirst-lab`，可見性選 **Private**。建立空倉庫，README、授權檔與 Git 忽略檔都由專案推送。 [GitHub 建立倉庫說明](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository)
2. 複製 GitHub 提示的 HTTPS clone URL。將下列 `OWNER` 換成實際帳號或組織，倉庫名稱也要相符。Git 從 bundle 複製時，`origin` 原本指向本機 bundle，這一步將其換成你已核對的私人倉庫。

```powershell
git remote set-url origin https://github.com/OWNER/thinkfirst-lab.git
git push -u origin main
```

3. 若 Git 或 Git Credential Manager 顯示授權頁，請使用瀏覽器登入你自己的 GitHub 帳號。回到 GitHub，確認頁面標示 **Private**，在 **Commits** 核對階段一、二的提交。認證資料由 GitHub 或本機憑證管理工具保管。 [GitHub CLI 認證說明](https://cli.github.com/manual/gh_auth_login)
4. 在私人倉庫的 **Settings → Collaborators** 邀請另外兩位成員。成員接受後各自用 `git clone`，開功能分支、提 PR，並使用自己的姓名與信箱。建議為 `main` 啟用審查與 CI 檢查。 [邀請協作者](https://docs.github.com/en/account-and-profile/how-tos/account-settings/inviting-collaborators-to-a-personal-repository)

## Cloud 無法直接附檔時

先依上方第 1 步建立一個 **Private** 空倉庫。在這個對話的共享桌面開啟 Terminal，從已驗證的專案 Git 直接推送完整歷史。這份專案目前未設定 remote，請把 `OWNER` 換成你剛建立的私人倉庫擁有者。

```sh
cd /workspace/thinkfirst-lab
git log --oneline --all
git remote add origin https://github.com/OWNER/thinkfirst-lab.git
git push -u origin main
```

若 Cloud 的 GitHub 連線尚未獲准，請在 Codex 環境的 GitHub 連線中授予該 **私人** 倉庫權限，再重試推送。登入及倉庫授權由你在 GitHub 完成；請勿把存取權杖、密碼或 API key 貼到對話。若 `origin` 已由你設定，先核對其 URL，再決定是否使用 `git remote set-url origin ...`。

推送完成後，在自己的電腦用 `git clone https://github.com/OWNER/thinkfirst-lab.git` 下載即可取得全部原始碼和提交。GitHub **Code → Download ZIP** 也可取得可執行源碼。需要原樣的 `ThinkFirst_Lab_Stage2.zip` 時，可由倉庫擁有者在私人倉庫建立 Release 並上傳交付包作附件，讓有權限的成員從 GitHub 下載。 [GitHub 管理 Release](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)

### 從私人 Release 下載原樣 ZIP

在確認推送成功後，可在共享桌面的 Terminal 檢查倉庫可見性並建立私人 Release 草稿。把 `OWNER` 換成你已核對的倉庫擁有者。只有在第一行顯示 `PRIVATE` 時，才繼續上傳。

```sh
gh repo view OWNER/thinkfirst-lab --json visibility --jq .visibility
gh release create stage2-handoff /workspace/shared/ThinkFirst_Lab_Stage2.zip /workspace/shared/ThinkFirst_Lab_Stage2.zip.sha256 --repo OWNER/thinkfirst-lab --target main --draft --title "ThinkFirst Lab Stage 2" --notes "Stage 2 source, Git history and verification report"
```

到私人倉庫的 **Releases** 開啟草稿，確認附件及可見性後發佈。再用自己電腦上的 Chrome 或 Edge 登入同一 GitHub 帳號，就可從該私人 Release 下載 ZIP。命令列如顯示登入、權限或配額問題，以倉庫擁有者核准的設定繼續。

原始 PRD 保留專案署名，練習的隱藏測資與參考解也包含在完整源碼中。請維持私人倉庫的權限，依團隊既定範圍分享。

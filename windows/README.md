# Making BuildRight.exe

You need Python 3.11 or newer, [Go](https://go.dev) 1.26 or newer, and the internet. It can be made on Windows, Mac or Linux.

    cd frontend && npm ci && npm run build && cd ../windows
    python pack.py ../../buildright-work        # any empty folder outside the project
    go install github.com/tc-hib/go-winres@v0.3.3 && go-winres make --arch amd64
    go build -trimpath -ldflags "-H windowsgui -s -w" -o ../BuildRight.exe .

On Mac or Linux, set `GOOS=windows GOARCH=amd64` for the last command.

- `pack.py` puts Python for Windows, the packages and `backend/app` in `payload.tar.xz`. Saved houses, keys and tests are not packed.
- `main.go` unpacks that on the first start, runs the server on this computer only, and shows it in an Edge or Chrome window without tabs.
  Without either browser it opens the usual one and shows a small box to close BuildRight.
- The file is not signed. To avoid the Windows warning for other people, it needs a code-signing certificate.

On GitHub, pushing a tag such as `v1.1` does all of this, starts the result as a test (`check.py`), and adds it to the releases.

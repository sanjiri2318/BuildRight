// BuildRight.exe: one file that holds BuildRight and everything it needs, and opens it in its own window.
//
// The first start unpacks the program to %LOCALAPPDATA%\BuildRight. Saved houses are kept there too, apart from the program,
// so a newer BuildRight.exe finds them again. The server listens on this computer only and stops when the window is closed.
//go:build windows

package main

import (
	"archive/tar"
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	_ "embed"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"
	"unsafe"

	"github.com/ulikunitz/xz"
	"golang.org/x/sys/windows"
	"golang.org/x/sys/windows/registry"
)

//go:embed payload.tar.xz
var payload []byte

//go:embed start.html
var startPage string

const title = "BuildRight"

// Always the same few ports, because the browser keeps the login for each address.
var ports = []int{47110, 47111, 47112, 47113}

func main() {
	err := run()
	note("end: %v", err)
	if err != nil {
		say("BuildRight could not start.\n\n"+err.Error(), windows.MB_ICONERROR)
		os.Exit(1)
	}
}

func run() error {
	base := os.Getenv("LOCALAPPDATA")
	if base == "" {
		return errors.New("Windows did not say where programs may keep their files.")
	}
	home := filepath.Join(base, title)
	data := filepath.Join(home, "data")
	if err := os.MkdirAll(data, 0o700); err != nil {
		return err
	}
	portFile := filepath.Join(home, "port.txt")
	diary = filepath.Join(data, "starts.txt")
	if i, err := os.Stat(diary); err == nil && i.Size() > 200_000 {
		_ = os.Remove(diary)
	}
	note("start")

	// A second double-click opens another window of the BuildRight that is already running.
	name, _ := windows.UTF16PtrFromString(`Local\BuildRight.app`)
	if _, err := windows.CreateMutex(nil, false, name); errors.Is(err, windows.ERROR_ALREADY_EXISTS) {
		note("already running, so only another window is opened")
		if b, err := os.ReadFile(portFile); err == nil {
			page := "http://127.0.0.1:" + strings.TrimSpace(string(b))
			if c := window(home, page); c != nil {
				return c.Start()
			}
			return browse(page)
		}
		return nil
	}

	port, err := freePort()
	if err != nil {
		return err
	}
	if err := os.WriteFile(portFile, []byte(fmt.Sprint(port)), 0o600); err != nil {
		return err
	}
	url := fmt.Sprintf("http://127.0.0.1:%d", port)

	// Everything started from here stops together with this program, even if it is ended from the Task Manager.
	job, err := newJob()
	if err != nil {
		return err
	}

	// The window opens at once with a "starting" page, which goes on to BuildRight as soon as it answers.
	first := filepath.Join(home, "start.html")
	if err := os.WriteFile(first, []byte(strings.ReplaceAll(startPage, "{{URL}}", url)), 0o600); err != nil {
		return err
	}
	shown := window(home, "file:///"+strings.ReplaceAll(strings.ReplaceAll(filepath.ToSlash(first), "%", "%25"), " ", "%20"))
	opened := time.Now()
	if shown != nil {
		if err := startIn(job, shown); err != nil {
			note("the browser did not start: %v", err)
			shown = nil
		}
	}
	if shown != nil {
		note("%s, port %d", filepath.Base(shown.Path), port)
	} else {
		note("no Edge or Chrome, port %d", port)
	}
	closed := make(chan struct{})
	if shown != nil {
		go func() {
			err := shown.Wait()
			note("the browser's first process ended: %v", err)
			// Edge sometimes starts itself again, so BuildRight goes on for as long as a window of it is there.
			for empty := 0; empty < 5; time.Sleep(400 * time.Millisecond) {
				if empty++; hasWindow(job) {
					empty = 0
				}
			}
			close(closed)
		}()
	}

	bring(data)
	program, err := unpack(home)
	if err != nil {
		return fmt.Errorf("The program could not be unpacked: %w", err)
	}
	note("unpacked")
	server, logFile, err := serve(job, program, data, port)
	if err != nil {
		return err
	}
	stopped := make(chan struct{})
	go func() { _ = server.Wait(); close(stopped) }()
	defer func() { _ = server.Process.Kill() }()

	if err := ready(url, stopped); err != nil {
		return fmt.Errorf("%w\n\nDetails are in %s", err, logFile)
	}
	note("ready")
	if shown != nil {
		select {
		case <-stopped:
			return fmt.Errorf("BuildRight stopped. Your saved houses are safe. Please open it again.\n\nDetails are in %s", logFile)
		case <-closed:
			if time.Since(opened) > 15*time.Second {
				note("the window was closed")
				return nil
			}
			// The browser passed the page on to a window it already had, so its closing cannot be seen from here.
		}
	}
	if shown == nil {
		if err := browse(url); err != nil {
			return err
		}
	}
	say("BuildRight is open in your browser.\n\nPress OK here when you have finished, to close it.", windows.MB_ICONINFORMATION)
	return nil
}

// diary is a short list of starts and ends, for finding out why BuildRight closed. It holds no names, plans or messages.
var diary string

func note(text string, values ...any) {
	if f, err := os.OpenFile(diary, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600); err == nil {
		fmt.Fprintf(f, "%s [%d] %s\r\n", time.Now().Format("2006-01-02 15:04:05"), os.Getpid(), fmt.Sprintf(text, values...))
		_ = f.Close()
	}
}

func say(text string, icon uint32) {
	t, _ := windows.UTF16PtrFromString(text)
	c, _ := windows.UTF16PtrFromString(title)
	_, _ = windows.MessageBox(0, t, c, icon|windows.MB_SETFOREGROUND)
}

func freePort() (int, error) {
	for _, p := range ports {
		if l, err := net.Listen("tcp", fmt.Sprintf("127.0.0.1:%d", p)); err == nil {
			_ = l.Close()
			return p, nil
		}
	}
	return 0, errors.New("Another program is using the addresses BuildRight needs. Restart the computer and try again.")
}

// unpack puts this version of the program in a folder of its own, once, and removes earlier versions.
func unpack(home string) (string, error) {
	sum := sha256.Sum256(payload)
	dir := filepath.Join(home, "program-"+hex.EncodeToString(sum[:6]))
	if _, err := os.Stat(filepath.Join(dir, "python.exe")); err == nil {
		return dir, nil
	}
	part := dir + ".part"
	if err := os.RemoveAll(part); err != nil {
		return "", err
	}
	x, err := xz.NewReader(bytes.NewReader(payload))
	if err != nil {
		return "", err
	}
	for t := tar.NewReader(x); ; {
		h, err := t.Next()
		if err == io.EOF {
			break
		}
		if err != nil {
			return "", err
		}
		if !filepath.IsLocal(h.Name) {
			return "", fmt.Errorf("unexpected name %q", h.Name)
		}
		to := filepath.Join(part, filepath.FromSlash(h.Name))
		if h.Typeflag == tar.TypeDir {
			if err := os.MkdirAll(to, 0o700); err != nil {
				return "", err
			}
			continue
		}
		if err := os.MkdirAll(filepath.Dir(to), 0o700); err != nil {
			return "", err
		}
		f, err := os.Create(to)
		if err != nil {
			return "", err
		}
		_, err = io.Copy(f, t)
		if err = errors.Join(err, f.Close()); err != nil {
			return "", err
		}
	}
	// a virus scanner may still be reading the new files, so renaming gets a few tries
	for i := 0; ; i++ {
		if err = os.Rename(part, dir); err == nil {
			break
		}
		if i == 40 {
			return "", err
		}
		time.Sleep(250 * time.Millisecond)
	}
	old, _ := filepath.Glob(filepath.Join(home, "program-*"))
	for _, o := range old {
		if o != dir {
			_ = os.RemoveAll(o)
		}
	}
	return dir, nil
}

// bring copies the houses saved with start.bat the first time, when this program stands in the BuildRight folder. The originals stay.
func bring(data string) {
	db := filepath.Join(data, "buildright.db")
	if _, err := os.Stat(db); err == nil {
		return
	}
	me, err := os.Executable()
	if err != nil {
		return
	}
	from := filepath.Join(filepath.Dir(me), "backend", "data")
	// the main file goes last, because its presence means that everything was copied
	for _, f := range []string{"secret.key", "buildright.db-wal", "buildright.db"} {
		b, err := os.ReadFile(filepath.Join(from, f))
		if err == nil {
			err = os.WriteFile(filepath.Join(data, f), b, 0o600)
		}
		if err != nil && !errors.Is(err, os.ErrNotExist) {
			return
		}
	}
}

func serve(job windows.Handle, program, data string, port int) (*exec.Cmd, string, error) {
	keyFile := filepath.Join(data, "secret.key")
	key, err := os.ReadFile(keyFile)
	if err != nil || len(bytes.TrimSpace(key)) < 32 {
		b := make([]byte, 48)
		if _, err := rand.Read(b); err != nil {
			return nil, "", err
		}
		key = []byte(base64.RawURLEncoding.EncodeToString(b))
		if err := os.WriteFile(keyFile, key, 0o600); err != nil {
			return nil, "", err
		}
	}
	logName := filepath.Join(data, "log.txt")
	log, err := os.Create(logName)
	if err != nil {
		return nil, "", err
	}
	defer log.Close()
	c := exec.Command(filepath.Join(program, "python.exe"), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", fmt.Sprint(port), "--log-level", "warning")
	c.Dir = filepath.Join(program, "backend")
	for _, e := range os.Environ() {
		if u := strings.ToUpper(e); !strings.HasPrefix(u, "PYTHON") && !strings.HasPrefix(u, "BUILDRIGHT_") {
			c.Env = append(c.Env, e)
		}
	}
	c.Env = append(c.Env, "PYTHONUTF8=1", "BUILDRIGHT_SECRET="+string(bytes.TrimSpace(key)), "BUILDRIGHT_DB=sqlite:///"+filepath.ToSlash(filepath.Join(data, "buildright.db")))
	c.Stdout, c.Stderr = log, log
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: windows.CREATE_NO_WINDOW}
	return c, logName, startIn(job, c)
}

func ready(url string, stopped <-chan struct{}) error {
	web := http.Client{Timeout: 2 * time.Second, Transport: &http.Transport{Proxy: nil}}
	for end := time.Now().Add(3 * time.Minute); time.Now().Before(end); {
		if r, err := web.Get(url + "/api/v1/health"); err == nil {
			_ = r.Body.Close()
			if r.StatusCode == http.StatusOK {
				return nil
			}
		}
		select {
		case <-stopped:
			return errors.New("Its server stopped while starting.")
		case <-time.After(200 * time.Millisecond):
		}
	}
	return errors.New("It took too long to start.")
}

// window is BuildRight in a window of its own: Edge, which is part of Windows, or Chrome, without tabs or an address bar.
// Extensions stay off, because those installed for the whole computer open their own welcome pages in a new profile.
func window(home, page string) *exec.Cmd {
	for _, name := range []string{"msedge.exe", "chrome.exe"} {
		if exe := find(name); exe != "" {
			return exec.Command(exe, "--app="+page, "--user-data-dir="+filepath.Join(home, "window"), "--no-first-run", "--no-default-browser-check",
				"--disable-background-mode", "--disable-extensions", "--window-size=1440,900")
		}
	}
	return nil
}

func find(name string) string {
	for _, root := range []registry.Key{registry.LOCAL_MACHINE, registry.CURRENT_USER} {
		if k, err := registry.OpenKey(root, `SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\`+name, registry.QUERY_VALUE); err == nil {
			v, _, err := k.GetStringValue("")
			_ = k.Close()
			v = strings.Trim(v, `"`)
			if _, gone := os.Stat(v); err == nil && gone == nil {
				return v
			}
		}
	}
	return ""
}

func browse(url string) error {
	verb, _ := windows.UTF16PtrFromString("open")
	file, _ := windows.UTF16PtrFromString(url)
	return windows.ShellExecute(0, verb, file, nil, nil, windows.SW_SHOWNORMAL)
}

func newJob() (windows.Handle, error) {
	job, err := windows.CreateJobObject(nil, nil)
	if err != nil {
		return 0, err
	}
	info := windows.JOBOBJECT_EXTENDED_LIMIT_INFORMATION{BasicLimitInformation: windows.JOBOBJECT_BASIC_LIMIT_INFORMATION{LimitFlags: windows.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE}}
	_, err = windows.SetInformationJobObject(job, windows.JobObjectExtendedLimitInformation, uintptr(unsafe.Pointer(&info)), uint32(unsafe.Sizeof(info)))
	return job, err
}

var inJob = windows.NewLazySystemDLL("kernel32.dll").NewProc("IsProcessInJob")

// looking is what hasWindow is busy with. Windows keeps every callback for good, so there is only one.
var looking struct {
	job   windows.Handle
	found bool
}

var eachWindow = syscall.NewCallback(func(w windows.HWND, _ uintptr) uintptr {
	var pid uint32
	if _, err := windows.GetWindowThreadProcessId(w, &pid); err != nil || !windows.IsWindowVisible(w) {
		return 1
	}
	if p, err := windows.OpenProcess(windows.PROCESS_QUERY_INFORMATION, false, pid); err == nil {
		var in int32
		ok, _, _ := inJob.Call(uintptr(p), uintptr(looking.job), uintptr(unsafe.Pointer(&in)))
		_ = windows.CloseHandle(p)
		if ok != 0 && in != 0 {
			looking.found = true
			return 0
		}
	}
	return 1
})

// hasWindow says whether a program started from here still has a window on the screen. Only one goroutine may ask.
func hasWindow(job windows.Handle) bool {
	looking.job, looking.found = job, false
	_ = windows.EnumWindows(eachWindow, nil)
	return looking.found
}

var resume = windows.NewLazySystemDLL("ntdll.dll").NewProc("NtResumeProcess")

// startIn starts a program that belongs to the job from its first moment, and so does everything that it starts.
func startIn(job windows.Handle, c *exec.Cmd) error {
	if c.SysProcAttr == nil {
		c.SysProcAttr = &syscall.SysProcAttr{}
	}
	c.SysProcAttr.CreationFlags |= windows.CREATE_SUSPENDED
	if err := c.Start(); err != nil {
		return err
	}
	p, err := windows.OpenProcess(windows.PROCESS_SET_QUOTA|windows.PROCESS_TERMINATE|windows.PROCESS_SUSPEND_RESUME, false, uint32(c.Process.Pid))
	if err == nil {
		defer windows.CloseHandle(p)
		err = windows.AssignProcessToJobObject(job, p)
		if state, _, _ := resume.Call(uintptr(p)); err == nil && state != 0 {
			err = fmt.Errorf("it could not go on (%#x)", state)
		}
	}
	if err != nil {
		_ = c.Process.Kill()
		_ = c.Wait()
	}
	return err
}

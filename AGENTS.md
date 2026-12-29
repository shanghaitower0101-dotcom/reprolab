# Working on ReproLab

ReproLab is a learning project and a Python reliability auditor.
Work one milestone at a time. Read [progress](docs/PROGRESS.md) and the
[roadmap](docs/ROADMAP.md) before starting. Explain important decisions and
new concepts as they arise. Keep changes small enough to review together.

## Execution environment

Codex Desktop starts in Windows PowerShell. Use the absolute Linux path of
your Ubuntu WSL2 checkout in place of `/home/<user>/projects/reprolab`.
Run **all Python, Git, testing and package management commands** inside
Ubuntu using this wrapper.

```powershell
wsl.exe -d Ubuntu --cd /home/<user>/projects/reprolab -- bash -lc "<command>"
```

Replace `<command>` with the Linux command, for example `git status`.
The initial development environment uses Python 3.12.3 and Git 2.43.0.
If WSL is inaccessible, resolve access before running development commands.
Opening the WSL folder from PowerShell alone does not select Linux tools.

## Engineering and safety

- Focus initially on Python scripts, CLI applications and small libraries on
  Linux. Prefer the standard library and explain any new dependency.
- Run only trusted local test programs during early development. A subprocess
  or virtual environment does not isolate untrusted code. Defer untrusted
  repositories, including their install steps, until isolation is adequate.
- Obtain approval before installing system software. Commit or push only
  when explicitly requested.
- Write tests for observable behavior, including failures. Report what ran,
  what passed or failed and what remains unverified. Never invent results.
- Base diagnostic conclusions on recorded executions. Label possible causes
  as hypotheses. Static analysis can suggest experiments but cannot verify
  runtime behavior.
- Update progress and affected documentation when behavior or scope changes.
  Keep planned features clearly marked. Avoid external AI services, a web
  frontend and cloud infrastructure in the initial scope.

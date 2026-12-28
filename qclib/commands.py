"""Help with terminal commands: a searchable list of examples.

FILE is replaced by the selected files, or the one under the cursor, and DEST by the folder in the
other panel; cmd_help() in app.py does that.
Other words in capitals are for the user to fill in, which is why a command is put on
the command line and never run straight away.
"""

import shutil

# (command, what it does). The description is the English source text; it is translated when shown,
# and the search in the list looks at both parts.
COMMANDS = [
    ("ls -lah", "List files with details"),
    ("find . -iname '*TEXT*'", "Find files by name"),
    ("grep -rni 'TEXT' .", "Search text in all files below this folder"),
    ("grep -n 'TEXT' FILE", "Search text in a file"),
    ("less FILE", "Page through a file"),
    ("tail -f FILE", "Follow a file while it grows"),
    ("wc -l FILE", "Count lines"),
    ("sort FILE | uniq -c | sort -rn", "Count how often each line occurs"),
    ("sed -i.bak 's/OLD/NEW/g' FILE", "Replace text in a file, keeping a .bak copy"),
    ("diff -u FILE OTHER", "Show the differences between two files"),
    ("file FILE", "Find out what kind of file this is"),
    ("sha256sum FILE", "Calculate a checksum"),
    ("chmod +x FILE", "Make a file executable"),
    ("sudo chown USER: FILE", "Change the owner of a file"),
    ("ln -s TARGET NAME", "Create a symbolic link"),
    ("tar czf archive.tar.gz FILE", "Pack into a tar.gz archive"),
    ("tar xf FILE", "Unpack a tar archive"),
    ("rsync -avh --progress FILE DEST", "Copy only what has changed"),
    ("du -sh * | sort -h", "Size of everything in this folder"),
    ("df -h", "Free disk space"),
    ("lsblk -f", "Show disks and partitions"),
    ("free -h", "Memory use"),
    ("top", "Show the busiest programs"),
    ("ps aux | grep 'NAME'", "Find a running program"),
    ("pkill NAME", "Stop a program by name"),
    ("systemctl status NAME", "Status of a service"),
    ("sudo systemctl restart NAME", "Restart a service"),
    ("journalctl -b -p err", "Errors in the system log since startup"),
    ("journalctl -fu NAME", "Follow the log of a service"),
    ("ip -br a", "Show network addresses"),
    ("ss -tulpn", "Show which programs listen on the network"),
    ("ping -c 4 HOST", "Test the connection to a computer"),
    ("curl -LO URL", "Download a file"),
    ("ssh USER@HOST", "Log in on another computer"),
    ("scp FILE USER@HOST:", "Copy a file to another computer"),
    ("sudo dnf upgrade", "Update all software"),
    ("sudo dnf install NAME", "Install software"),
    ("dnf search NAME", "Search for software"),
    ("sudo apt update && sudo apt upgrade", "Update all software"),
    ("sudo apt install NAME", "Install software"),
    ("apt search NAME", "Search for software"),
    ("sudo pacman -Syu", "Update all software"),
    ("sudo pacman -S NAME", "Install software"),
    ("pacman -Ss NAME", "Search for software"),
    ("git status", "Git: what has changed"),
    ("git diff", "Git: show the changes line by line"),
    ("git log --oneline --graph", "Git: short history"),
    ("git commit -am 'TEXT'", "Git: commit all changes"),
]


def program(cmd):
    """The program a command is about: the word after sudo, if there is one. Used for `man`, and to see if it exists."""
    return cmd.removeprefix("sudo ").split()[0]


def available():
    """The (command, description) pairs whose program is on this computer.

    So everyone sees the examples for their own package manager only, and hardly any command is
    offered that would fail with "command not found". Only the program from program() is looked up, not
    sudo or what comes after a | or &&; those are there on nearly every system.
    """
    return [(c, d) for c, d in COMMANDS if shutil.which(program(c))]

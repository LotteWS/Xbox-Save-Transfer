import sys

if __name__ == "__main__":
    if sys.argv[1:2] == ["--xbox-session"]:
        from xbox_transfer.gateway import run_session

        sys.exit(run_session(sys.argv[2:]))
    else:
        from xbox_transfer.desktop import main

        main()

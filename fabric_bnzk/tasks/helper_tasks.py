import os

from fabric.api import abort, cd, env, hide, roles, run, task
from fabric.contrib.console import confirm
from fabric.contrib.project import rsync_project
from fabric.utils import puts


@task
@roles("web")
def version():
    """
    Get installed version from each server.
    """
    with cd(env.project_dir):
        run("git describe --tags")
        run("git log --graph --pretty=oneline -n20")


@task
@roles("web")
def get_media():
    """
    get media files. path by convention, adapt if needed.
    """
    # trivial version
    # get(os.path.join(env.project_dir, 'public', 'media'), 'public/media')
    if getattr(env, "custom_media_root", None):
        remote_dir = env.custom_media_root
        if remote_dir[-1] == "/":
            # cannot end with a slash! rsync is not working!
            remote_dir = remote_dir[0:-1]
    else:
        remote_dir = os.path.join(
            env.project_dir,
            "public",
            "media",
        )
    local_dir = os.path.join("public")
    extra_opts = ""
    # extra_opts = "--dry-run"
    rsync_project(
        remote_dir=remote_dir,
        local_dir=local_dir,
        upload=False,
        delete=True,
        extra_opts=extra_opts,
    )


@task
@roles("web")
def put_media():
    """
    put media files. path by convention, adapt if needed.
    """
    yes_no1 = confirm(
        "Will overwrite your remote media files! Continue?",
        default=False,
    )
    if not yes_no1:
        return
    yes_no2 = confirm("Are you sure?", default=False)
    if not yes_no2:
        return

    # go for it!
    if getattr(env, "custom_media_root", None):
        cust = env.custom_media_root
        remote_dir, to_remove = os.path.split(env.custom_media_root)
        if not to_remove:
            # custom media root ended with a slash - let's do it again!
            remote_dir, to_remove = os.path.split(cust)
    else:
        remote_dir = os.path.join(
            env.project_dir,
            "public",
        )
    local_dir = os.path.join("public", "media")
    extra_opts = ""
    # extra_opts = "--dry-run"
    rsync_project(
        remote_dir=remote_dir,
        local_dir=local_dir,
        upload=True,
        delete=True,
        extra_opts=extra_opts,
    )


def virtualenv(command):
    """
    Run a command in the virtualenv. This prefixes the command with the source
    command.
    Usage:
        virtualenv('pip install django')
    """
    source = "source {virtualenv_dir}/bin/activate && ".format(**env)
    run(source + command)


@task
@roles("web")
def dj(command):
    """
    Run a Django manage.py command on the server.
    """
    cmd_prefix = "cd {project_dir}".format(**env)
    if getattr(env, "custom_manage_py_root", None):
        cmd_prefix = "cd {}".format(env.custom_manage_py_root)
    source_env_prefix = ""
    if getattr(env, "source_env", False) and getattr(env, "env_file", None):
        file = ".env"
        if env.get("remote_env_file", None):
            file = env.get("remote_env_file")
        source_env_prefix = " && source {}".format(file)
    virtualenv(
        "{cmd_prefix} {source_env_prefix} && export DJANGO_SETTINGS_MODULE={project_conf} && ./manage.py {dj_command}".format(
            dj_command=command,
            cmd_prefix=cmd_prefix,
            source_env_prefix=source_env_prefix,
            **env,
        )
    )


@task
@roles("web")
def shell(command):
    """
    Run an arbitrary command on the server.
    """
    run(command)


@task
@roles("web")
def memory():
    """
    Run an arbitrary command on the server.
    """
    run(
        "ps -U %s --no-headers -o rss | awk '{ sum+=$1} END {print int(sum/1024) \"MB\"}'"
        % (env.main_user)
    )


@task
@roles("web")
def check_old_logs(days):
    """List Nginx and Supervisor log files unchanged for at least N days."""
    if not str(days).isdecimal() or int(days) < 1:
        abort("days must be a positive integer")

    # find -mtime +N counts strictly more than N complete 24-hour periods.
    cutoff = int(days) - 1
    with hide("running"):
        result = run(
            f"""
            checked=no
            for dir in "$HOME/nginx/logs" "$HOME/supervisor/logs"; do
                [ -d "$dir" ] && [ ! -L "$dir" ] || continue
                checked=yes
                find "$dir" -type f -mtime +{cutoff} -print || exit 1
            done
            if [ "$checked" = no ]; then
                echo "No log directories found."
            fi
            """,
            pty=False,
        )
    if result.succeeded and not result:
        puts("No old log files found.")


def fix_permissions(path="."):
    """
    Fix the file permissions. what a hack.
    """
    puts("no need for fixing permissions yet!")
    return

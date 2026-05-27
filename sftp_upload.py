import os
import argparse
import paramiko
import errno

HOST = '111.19.156.30'
PORT = 39821
USER = 'sftpuser1'
PASSWORD = 'K9$pQ3!zX7&rT2@wV'

def _ensure_remote_dir(sftp, dir_path: str):
    parts = [p for p in dir_path.split('/') if p]
    path = ''
    for part in parts:
        path = ('/' + path + '/' + part).replace('//', '/') if path else '/' + part
        try:
            sftp.stat(path)
        except Exception:
            sftp.mkdir(path)

def _find_writable_dir(sftp, preferred: str | None):
    candidates = []
    try:
        home = sftp.normalize('.')
    except Exception:
        home = '/'
    if preferred:
        try:
            candidates.append(sftp.normalize(preferred))
        except Exception:
            candidates.append(preferred)
    candidates.append(home)
    for name in ('incoming', 'upload', 'uploads', 'data'):
        candidates.append((home.rstrip('/') + '/' + name))

    for base in candidates:
        try:
            _ensure_remote_dir(sftp, base)
            test_path = (base.rstrip('/') + '/.__perm_test__')
            with sftp.file(test_path, 'wb') as f:
                f.write(b'1')
            sftp.remove(test_path)
            return base
        except IOError as e:
            if getattr(e, 'errno', None) == errno.EACCES:
                continue
        except Exception:
            continue
    raise PermissionError('no writable directory found; specify --remote-dir with a writable path')

def upload(local_path: str, remote_dir: str = None, remote_name: str = None):
    if not os.path.isfile(local_path):
        raise FileNotFoundError(local_path)
    if remote_name is None:
        remote_name = os.path.basename(local_path)
    transport = paramiko.Transport((HOST, PORT))
    transport.connect(username=USER, password=PASSWORD)
    sftp = paramiko.SFTPClient.from_transport(transport)
    base = _find_writable_dir(sftp, remote_dir)
    remote_path = (base.rstrip('/') + '/' + remote_name)
    sftp.put(local_path, remote_path)
    sftp.close()
    transport.close()
    print(f'Uploaded: {local_path} -> {remote_path}')

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--local', required=True)
    p.add_argument('--remote-dir', default=None)
    p.add_argument('--remote-name', default=None)
    args = p.parse_args()
    upload(args.local, args.remote_dir, args.remote_name)

if __name__ == '__main__':
    main()

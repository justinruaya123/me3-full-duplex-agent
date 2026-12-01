"""Native handle checks for the Windows document reader."""

import msvcrt
import os
import stat
from contextlib import contextmanager

import win32api
import win32file
import win32security


@contextmanager
def source_handle(path, *, directory):
    flags = win32file.FILE_FLAG_OPEN_REPARSE_POINT
    if directory:
        flags |= win32file.FILE_FLAG_BACKUP_SEMANTICS
    # Hold each ancestor open without delete sharing during traversal.
    handle = win32file.CreateFile(str(path), win32file.GENERIC_READ,
                                  win32file.FILE_SHARE_READ, None,
                                  win32file.OPEN_EXISTING, flags, None)
    try:
        attrs = win32file.GetFileInformationByHandle(handle)[0]
        if attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Refusing a linked document path")
        if bool(attrs & stat.FILE_ATTRIBUTE_DIRECTORY) != directory:
            raise ValueError("Document path changed type")
        yield handle
    finally:
        handle.Close()


@contextmanager
def regular_stream(path):
    with source_handle(path, directory=False) as handle:
        duplicate = win32api.DuplicateHandle(win32api.GetCurrentProcess(), handle,
                                             win32api.GetCurrentProcess(), 0, False, 2)
        fd = msvcrt.open_osfhandle(duplicate.Detach(), os.O_RDONLY | os.O_BINARY)
        with os.fdopen(fd, "rb") as stream:
            yield stream


def private_directory(path):
    security = win32security
    info = security.GetNamedSecurityInfo(str(path), security.SE_FILE_OBJECT,
                                         security.DACL_SECURITY_INFORMATION |
                                         security.OWNER_SECURITY_INFORMATION)
    acl = info.GetSecurityDescriptorDacl()
    if acl is None:
        return False
    token = security.OpenProcessToken(win32api.GetCurrentProcess(), 8)
    try:
        user, _ = security.GetTokenInformation(token, security.TokenUser)
    finally:
        token.Close()
    allowed = (user, security.CreateWellKnownSid(security.WinLocalSystemSid),
               security.CreateWellKnownSid(security.WinBuiltinAdministratorsSid))
    if info.GetSecurityDescriptorOwner() not in allowed:
        return False
    allowed += (security.ConvertStringSidToSid("S-1-3-4"),)  # OWNER RIGHTS
    for i in range(acl.GetAceCount()):
        header, _, *values = acl.GetAce(i)
        if header[0] == security.ACCESS_DENIED_ACE_TYPE:
            continue
        if header[0] != security.ACCESS_ALLOWED_ACE_TYPE or values[-1] not in allowed:
            return False
    return True

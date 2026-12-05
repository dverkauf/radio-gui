"""Attach an inherited PTY slave before exec; no Qt imports or fork in Qt process."""
import fcntl
import os
import sys
import termios

if __name__=='__main__':
    slave=int(sys.argv[1]);fcntl.ioctl(slave,termios.TIOCSCTTY,0)
    for fd in (0,1,2):os.dup2(slave,fd)
    if slave>2:os.close(slave)
    os.execv('/bin/bash',['bash','--noprofile','--norc','-i','+m'])

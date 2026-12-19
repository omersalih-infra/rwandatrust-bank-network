import socket
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("10.10.50.11", 25))
s.listen(5)
while True:
    c, _ = s.accept()
    c.sendall(b"220 mail.rwandatrust.rw ESMTP\r\n")
    c.close()

@echo off
cls
:start

rasdial "VPN Connection 1" dhruvg@sparkcognition.com Qwerty@12
timeout /t 60

rasdial /disconnect

rasdial "VPN Connection 2" dhruvg@sparkcognition.com Qwerty@12
timeout /t 60

rasdial /disconnect

rasdial "VPN Connection 3" dhruvg@sparkcognition.com Qwerty@12
timeout /t 60

rasdial /disconnect

goto start

1. Open ubunutu terminal and run
sudo service redis-server start

2. Test
redis-cli ping

---
To connect to postgres through powershell terminal

'''
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -U postgres -h localhost -p 5432 -d postgres
'''
---
To check Redis
Open ubunut and run command:
sudo service redis-server status

ss -tulpn | grep 6379

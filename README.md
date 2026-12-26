# Ticketpress

Design your own printable movie tickets and collect them in an album. The user interface is available in German and English.

## Features
- Ticket designer (55 × 160 mm) with poster, title logo, seat and your own QR code
- Movie search and posters via TMDB
- Album with search, year filter and sorting
- Statistics: time spent at the cinema per year

## Quick start (Docker)
```sh
git clone https://github.com/USERNAME/ticketpress.git
cd ticketpress
cp .env.example .env   # optional: add your TMDB API key
docker compose up -d --build
```
Open `http://SERVER-IP/ticketpress` or `/ticketalbum`.

Without `TMDB_API_KEY` the administrator can enter the key on the website. All data is stored in `./data`.

## Without Docker
On Debian or Ubuntu, run `sh install.sh` as root.

## Security
On first start you create an administrator. Each user has separate data. Run it only in your home network or behind a VPN. For HTTPS use a reverse proxy.

Self-made tickets do not replace a valid admission ticket.

## Credits
This product uses the TMDB API but is not endorsed or certified by TMDB.

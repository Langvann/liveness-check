#!/usr/bin/env python3
"""Sjekk DNS og HTTP for ID/URL-linjer eller ett domenenavn per linje.

Eksempler:
    python3 liveness_check.py --limit 20
    python3 liveness_check.py --timeout 10 --workers 20

Bruker bare Pythons standardbibliotek. HTTP-status (også 4xx/5xx) betyr
at siden svarer. Dette sjekker tilgjengelighet, ikke innhold eller JavaScript.
Timeout gjelder HTTP-forbindelser; DNS bruker operativsystemets tidsgrenser.
"""

import argparse
import csv
import http.client
import socket
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener


BASE_DIR = Path(__file__).resolve().parent
FIELDS = ["id", "url", "kategori", "http_status", "svar_url", "melding"]


def read_seeds(path, limit=None):
    seeds = []
    with path.open(encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) == 1:
                seed_id, url = "", parts[0]
            elif len(parts) == 2:
                seed_id, url = parts
            else:
                raise ValueError(f"Linje {line_number}: forventet domene/URL eller ID og URL")
            seeds.append((seed_id, url))
            if limit is not None and len(seeds) >= limit:
                break
    return seeds


def check_seed(seed, timeout):
    seed_id, original_url = seed
    url = original_url if "://" in original_url else "https://" + original_url
    result = dict.fromkeys(FIELDS, "")
    result.update(id=seed_id, url=original_url)
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Forventet HTTP(S)-URL eller domenenavn")
        host = parsed.hostname.encode("idna").decode("ascii")
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except (ValueError, UnicodeError) as error:
        result.update(kategori="Ugyldig adresse", melding=str(error))
        return result

    try:
        socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        result.update(kategori="DNS-feil", melding=str(error))
        return result
    except OSError as error:
        result.update(kategori="DNS-feil", melding=str(error))
        return result

    # Behold eventuell sti/query, og konverter internasjonale domenenavn til IDNA.
    url = parsed._replace(netloc=parsed.netloc.replace(parsed.hostname, host)).geturl()
    request = Request(url, headers={"User-Agent": "DomainLivenessCheck/1.0"})
    # Direkte forespørsel, slik at miljøets proxy ikke skjuler DNS-/nettverksfeil.
    opener = build_opener(ProxyHandler({}))
    try:
        with opener.open(request, timeout=timeout) as response:
            result.update(
                kategori="Svarer", http_status=response.status,
                svar_url=response.geturl(), melding="HTTP-svar mottatt",
            )
    except HTTPError as error:
        result.update(
            kategori="Svarer", http_status=error.code,
            svar_url=error.geturl(), melding=f"HTTP {error.code}: {error.reason}",
        )
        error.close()
    except (URLError, OSError, ValueError, http.client.HTTPException) as error:
        reason = getattr(error, "reason", error)
        result.update(kategori="Svarer ikke", melding=str(reason))
    return result


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Må være større enn null")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", nargs="?", type=Path, default=BASE_DIR / "unknown_errors_seeds.txt")
    parser.add_argument("--output", type=Path, default=BASE_DIR / "liveness_results.tsv")
    parser.add_argument("--timeout", type=positive_int, default=10, help="HTTP-timeout i sekunder (standard: 10)")
    parser.add_argument("--workers", type=positive_int, default=10, help="Parallelle sjekker (standard: 10)")
    parser.add_argument("--limit", type=positive_int, help="Sjekk bare de første N linjene")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Input og output må være forskjellige filer")
    try:
        seeds = read_seeds(args.input, args.limit)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    counts = Counter()
    with args.output.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS, delimiter="\t")
        writer.writeheader()
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = {executor.submit(check_seed, seed, args.timeout): seed for seed in seeds}
            for completed, future in enumerate(as_completed(futures), 1):
                result = future.result()
                writer.writerow(result)
                output.flush()
                counts[result["kategori"]] += 1
                print(f"[{completed}/{len(seeds)}] {result['kategori']}: {result['url']} — {result['melding']}", flush=True)
    print("\nOppsummering:")
    for category in ("Svarer", "DNS-feil", "Svarer ikke", "Ugyldig adresse"):
        print(f"  {category}: {counts[category]}")
    print(f"Resultater: {args.output.resolve()}")


if __name__ == "__main__":
    main()

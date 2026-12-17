# MX06 Thermal Printer pro Home Assistant

Vlastní lokální integrace pro IZOXIS / Fun Print MX06. Používá Bluetooth
spravované Home Assistantem, včetně aktivní ESPHome Bluetooth proxy.
PC ani internet nejsou k běžnému tisku potřeba. Při první instalaci může HA
stahovat chybějící Python závislosti.

## Instalace

1. Zkopírujte celou složku `custom_components/mx06_printer` do
   `/config/custom_components/mx06_printer` na HA.
2. Restartujte Home Assistant.
3. V Nastavení → Zařízení a služby přidejte **MX06 Thermal Printer**.
   Přijměte objevenou tiskárnu nebo zadejte její Bluetooth adresu.
4. Tiskárnu zapněte poblíž proxy a odpojte ji od Fun Print.
5. Zařízení má tlačítko **Test print**. Libovolný text tiskne akce níže.

```yaml
action: mx06_printer.print_text
data:
  address: "AA:BB:CC:DD:EE:FF"  # Nahraďte skutečnou adresou tiskárny.
  text: |-
    Nákupní seznam
    Chléb, mléko, máslo
    České znaky: ěščřžýáíéůú
  font_size: 23
  bold: true
  energy: 18432
```

Intenzita 18432 je 0x4800 (o 12,5 % vyšší číselné nastavení než při prvním
testu 0x4000; nejde o měření tepla). Text se zalamuje na 384 bodů.
Maximálně 4000 znaků a 2400 obrazových řádků na úlohu. Výstup je černobílý.
Tiskárnu zatím neumíme probudit z hlubokého spánku na dálku.

Souběžné tisky jsou odmítnuty. Neúspěšný tisk se automaticky neopakuje,
protože část papíru už mohla být vytištěna. Událost `mx06_printer_job_sent`
potvrzuje odeslání dat, nikoliv fyzické dokončení tisku. Integrace nehlásí
neověřený stav baterie ani papíru.

## Stav a ověření

### Nastavení tisku (verze 0.2.0)

V **Nastavení → Zařízení a služby → MX06 Thermal Printer → Konfigurovat**
lze uložit výchozí písmo, velikost 12–48 bodů, běžnou/tučnou váhu,
kurzívu, zarovnání, okraje 0–48 bodů, řádkování 0–24 bodů,
intenzitu 8192–24576 a závěrečný posun papíru 0–256 bodů.
Rodiny: `sans` (bezpatkové), `serif` (patkové), `mono` (pevná šířka).
Přibližně 8 bodů odpovídá 1 mm. Malý posun může nechat text uvnitř tiskárny.
Volby se projeví při příští úloze bez restartu. Tlačítko testu je také používá.

V akci `mx06_printer.print_text` lze stejné volby přepsat pro jedinou úlohu:
`font_family`, `font_size`, `bold`, `italic`, `alignment`, `margin`,
`line_spacing`, `energy`, `feed_rows`. Vynechané parametry použijí uložené
nastavení; staré automatizace s explicitními parametry si je zachovají.
Všechny fonty jsou součástí balíčku, nestahují se při tisku.

- Ověřen přenos na skutečnou MX06 přes XIAO ESP32-C3.
- Lokální testy pokrývají pakety, pořadí bitů, posun papíru,
  zalamování češtiny, limity a pozastavení přenosu.
- Spuštění testů: `python -m unittest discover -s tests -v`.
- Načtení a tisk přímo z HA je nutné ověřit po instalaci; samotný PC test
  neověřuje HA Bluetooth backend ani jeho verzi.
- Integrace se instaluje ručně podle postupu nahoře.

## Volitelná Bluetooth proxy

Příklad pro XIAO ESP32-C3 je v [esphome](esphome/xiao-bluetooth-proxy.yaml).
Zkopírujte [vzor](esphome/secrets.example.yaml) jako secrets.yaml vedle konfigurace
nebo použijte existující ESPHome secrets.yaml se stejnými názvy klíčů.

## Zdroje

Formát protokolu: [Cat-Printer](https://github.com/NaitLee/Cat-Printer),
zejména CC0 `printer_lib/commander.py` a `models.py`.
HA rozhraní: [Bluetooth API](https://developers.home-assistant.io/docs/core/bluetooth/api/).
Přibalené fonty DejaVu mají licenci v `fonts/LICENSE`.
Balíček neobsahuje Wi-Fi hesla, API klíč proxy ani zálohu firmware.

"""Shared defaults and validation for saved options and per-job overrides."""
import voluptuous as vol
from homeassistant.helpers import config_validation as cv

DEFAULTS = dict(font_family='sans',font_size=23,bold=True,italic=False,
                alignment='left',margin=12,line_spacing=5,energy=18432,feed_rows=128)
VALIDATORS = {
    'font_family':vol.In(['sans','serif','mono']),
    'font_size':vol.All(vol.Coerce(int),vol.Range(min=12,max=48)),
    'bold':cv.boolean,
    'italic':cv.boolean,
    'alignment':vol.In(['left','center','right']),
    'margin':vol.All(vol.Coerce(int),vol.Range(min=0,max=48)),
    'line_spacing':vol.All(vol.Coerce(int),vol.Range(min=0,max=24)),
    'energy':vol.All(vol.Coerce(int),vol.Range(min=8192,max=24576)),
    'feed_rows':vol.All(vol.Coerce(int),vol.Range(min=0,max=256)),
}

def options_schema(current):
    return vol.Schema({vol.Required(key,default=current.get(key,value)):VALIDATORS[key]
                       for key,value in DEFAULTS.items()})

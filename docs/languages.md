# Languages

Every language has a model, which can cover several related languages. Models are downloaded when one of their languages
is first used, or at startup for the languages in [`ASR_LANGUAGES`](environmental-variables.md#languages).

Requests can name a language by its code, with or without a region (`en`, `en-US`), or by its English name. Where the
table lists several codes, they are writing systems or dialects. The first one is used unless another one is requested
or listed in `ASR_LANGUAGES`; they sound alike, so automatic detection cannot tell them apart.

| Language | Codes | Model | Download |
|----------|-------|-------|----------|
| Afrikaans | `af` | `nl-sv-no-da-is-af` | 38 MB |
| Albanian | `sq` | `ro-sq` | 37 MB |
| Amharic | `am` | `am` | 37 MB |
| Arabic | `ar`, `ar-EG`, `ar-Levantine`, `ar-Gulf`, `ar-IQ`, `ar-MA`, `ar-DZ`, `ar-TN`, `ar-LY`, `ar-SD`, `ar-YE`, `ar-MR` | `ar` | 31 MB |
| Armenian | `hy` | `ka-hy` | 37 MB |
| Assamese | `as` | `gu-bn-pa-si-or-as` | 38 MB |
| Azerbaijani | `az` | `tr-az` | 31 MB |
| Bashkir | `ba` | `tt-ba` | 38 MB |
| Belarusian | `be` | `be` | 37 MB |
| Bengali | `bn` | `bn` | 36 MB |
| Bosnian | `bs` | `bg-sr-hr-bs-sl-mk` | 37 MB |
| Bulgarian | `bg` | `bg-sr-hr-bs-sl-mk` | 37 MB |
| Burmese | `my` | `my` | 36 MB |
| Cantonese | `yue` | `yue` | 40 MB |
| Chinese | `zh-Hans`, `zh-Hant` | `zh` | 37 MB |
| Croatian | `hr` | `bg-sr-hr-bs-sl-mk` | 37 MB |
| Czech | `cs` | `pl-cs-sk` | 32 MB |
| Danish | `da` | `nl-sv-no-da-is-af` | 38 MB |
| Dutch | `nl` | `nl-sv-no-da-is-af` | 38 MB |
| English | `en` | `en-ru-uk` | 33 MB |
| Estonian | `et` | `hu-fi-et` | 38 MB |
| Finnish | `fi` | `hu-fi-et` | 38 MB |
| French | `fr` | `fr-de` | 32 MB |
| Georgian | `ka` | `ka-hy` | 37 MB |
| German | `de` | `fr-de` | 32 MB |
| Greek | `el` | `el` | 36 MB |
| Gujarati | `gu` | `gu-bn-pa-si-or-as` | 38 MB |
| Hebrew | `he` | `he` | 38 MB |
| Hindi | `hi`, `hi-Deva` | `hi-mr-ur` | 32 MB |
| Hungarian | `hu` | `hu-fi-et` | 38 MB |
| Icelandic | `is` | `nl-sv-no-da-is-af` | 38 MB |
| Indonesian | `id` | `id-ms` | 31 MB |
| Italian | `it` | `en-es-it-pt` | 32 MB |
| Japanese | `ja`, `ja-Hira`, `ja-Kana` | `ja` | 39 MB |
| Kannada | `kn` | `ta-te-kn-ml` | 39 MB |
| Kazakh | `kk` | `kk-ky` | 38 MB |
| Khmer | `km` | `en-km` | 30 MB |
| Korean | `ko` | `ko` | 38 MB |
| Kurdish | `ku-Kurmanji`, `ku-Sorani` | `ku` | 37 MB |
| Kyrgyz | `ky` | `kk-ky` | 38 MB |
| Lao | `lo` | `th-lo` | 37 MB |
| Latvian | `lv` | `lt-lv` | 37 MB |
| Lithuanian | `lt` | `lt-lv` | 37 MB |
| Macedonian | `mk` | `bg-sr-hr-bs-sl-mk` | 37 MB |
| Malay | `ms` | `id-ms` | 31 MB |
| Malayalam | `ml` | `ta-te-kn-ml` | 39 MB |
| Marathi | `mr`, `mr-Deva` | `hi-mr-ur` | 32 MB |
| Mongolian | `mn` | `mn` | 37 MB |
| Norwegian | `no-Bokmål`, `no-Nynorsk` | `nl-sv-no-da-is-af` | 38 MB |
| Odia | `or` | `gu-bn-pa-si-or-as` | 38 MB |
| Persian | `fa` | `fa` | 36 MB |
| Polish | `pl` | `pl-cs-sk` | 32 MB |
| Portuguese | `pt` | `en-es-it-pt` | 32 MB |
| Punjabi | `pa` | `gu-bn-pa-si-or-as` | 38 MB |
| Romanian | `ro` | `ro-sq` | 37 MB |
| Russian | `ru` | `en-ru-uk` | 33 MB |
| Serbian | `sr`, `sr_latn` | `bg-sr-hr-bs-sl-mk` | 37 MB |
| Sinhala | `si` | `gu-bn-pa-si-or-as` | 38 MB |
| Slovak | `sk` | `pl-cs-sk` | 32 MB |
| Slovenian | `sl` | `bg-sr-hr-bs-sl-mk` | 37 MB |
| Spanish | `es` | `en-es-it-pt` | 32 MB |
| Swedish | `sv` | `nl-sv-no-da-is-af` | 38 MB |
| Tajik | `tg` | `tg` | 37 MB |
| Tamil | `ta` | `ta-te-kn-ml` | 39 MB |
| Tatar | `tt` | `tt-ba` | 38 MB |
| Telugu | `te` | `ta-te-kn-ml` | 39 MB |
| Thai | `th` | `th-lo` | 37 MB |
| Turkish | `tr` | `tr-az` | 31 MB |
| Turkmen | `tk` | `tk` | 37 MB |
| Ukrainian | `uk` | `en-ru-uk` | 33 MB |
| Urdu | `ur` | `hi-mr-ur` | 32 MB |
| Uzbek | `uz-Latn`, `uz-Latin-Russian`, `uz-Cyrl` | `uz` | 34 MB |
| Vietnamese | `vi` | `vi` | 37 MB |

The accuracy of every language is listed in the [TinyASR README](https://github.com/dkaraush/tinyasr#models).

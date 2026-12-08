"""\"Firma kaynakları\" grubu: şehir + OpenStreetMap; hangi kaynakların kullanılacağını gösterir.

Özet satırı grubun kendi alanlarından (şehir, OSM) VE başka yerlerden (meslek, Google Places
düğmesi, anahtar kayıtlı mı) hesaplanır; ikincisini grup bilmez, barındıran pencere `context`
çağrısıyla verir. Başka bir alan değişince barındıran pencere `update_hint()`i çağırır.
"""
from dataclasses import dataclass
from typing import Any, Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QWidget,
)

from src.company_finder.source_selector import SourceSettings, select_sources
from src.core.cities import CityPreset
from src.core.countries import CountryPreset, load_countries
from src.core.custom_profession import CUSTOM_PROFESSION_ID
from src.core.professions import ProfessionPreset
from src.ui.settings_data import SOURCE_LABELS_TR, SettingsForm
from src.ui.settings_groups.common import hint_label, populate_city_combo

#: OpenStreetMap verisi ODbL lisanslı; arayüzde atıf zorunlu (PLAN.md Adım 10.6 notları).
OSM_ATTRIBUTION_TR = "Harita verisi © OpenStreetMap katkıcıları (ODbL)."


@dataclass(frozen=True)
class SourcesContext:
    """Kaynak özetinin grubun DIŞINDAN okuduğu değerler."""

    profession_id: Optional[str] = None
    use_google_places: bool = False
    has_places_key: bool = False
    #: `profession_id == "diger"` iken kullanıcının ad/kelimelerinden üretilmiş paket (geçersizse `None`).
    custom_profession: Optional[ProfessionPreset] = None


class SourcesGroup(QGroupBox):
    def __init__(
        self,
        cities: dict[str, CityPreset],
        profession_presets: dict[str, ProfessionPreset],
        context: Callable[[], SourcesContext] = SourcesContext,
        parent: Optional[QWidget] = None,
        countries: Optional[dict[str, CountryPreset]] = None,
    ) -> None:
        super().__init__("Firma kaynakları", parent)
        self._cities = cities
        self._profession_presets = profession_presets
        self._context = context
        form = QFormLayout()

        self.city_combo = QComboBox(self)
        populate_city_combo(self.city_combo, self._cities)
        self.city_combo.currentIndexChanged.connect(self.update_hint)
        form.addRow("Şehir", self.city_combo)

        self.city_queue_edit = QLineEdit(self)
        self.city_queue_edit.setPlaceholderText("örn. 26, 35 (boş bırakılabilir)")
        self.city_queue_edit.setToolTip(
            "İlk şehrin firmaları bitince bu şehirler sırayla taranır (plaka kodu, virgülle)."
        )
        form.addRow("Sonraki şehirler", self.city_queue_edit)

        self.use_osm_check = QCheckBox(
            "OpenStreetMap'ten firma bul (anahtar gerekmez, ücretsiz)", self
        )
        self.use_osm_check.stateChanged.connect(self.update_hint)
        form.addRow(self.use_osm_check)

        self.country_list = QListWidget(self)
        self.country_list.setToolTip(
            "Seçtiğin ülkelerde meslek paketine göre OpenStreetMap'ten firma aranır (şehirden bağımsız)."
        )
        for code, country in sorted(
            (countries if countries is not None else load_countries()).items(),
            key=lambda pair: pair[1].name_tr,
        ):
            item = QListWidgetItem(f"{country.name_tr} ({code})")
            item.setData(Qt.UserRole, code)
            item.setFlags(item.flags() | item.flags().ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.country_list.addItem(item)
        form.addRow("Yurt dışı ülkeler", self.country_list)

        self.sources_hint_label = hint_label("", self)
        form.addRow(self.sources_hint_label)

        attribution = hint_label(OSM_ATTRIBUTION_TR, self, wrap=False)
        form.addRow(attribution)

        self.setLayout(form)

    def update_hint(self, *_args) -> None:
        """Ekrandaki şehir/OSM/meslek seçimiyle kullanılacak kaynakları gösterir (yalnızca bilgi;
        Otopilot'a bağlantı Adım 10.6d'de)."""
        context = self._context()
        if context.profession_id == CUSTOM_PROFESSION_ID:
            profession = context.custom_profession
        else:
            profession = (
                self._profession_presets.get(context.profession_id) if context.profession_id else None
            )
        sources = select_sources(
            profession,
            self.city_combo.currentData(),
            SourceSettings(
                use_osm=self.use_osm_check.isChecked(),
                use_google_places=context.use_google_places,
                has_places_key=context.has_places_key,
            ),
            self._cities,
        )
        names = ", ".join(SOURCE_LABELS_TR[source] for source in sources)
        self.sources_hint_label.setText(
            f"Bu seçimle kullanılacak kaynaklar: {names}."
            if sources
            else "Bu seçimle otomatik kaynak yok (meslek ve şehir seçin). CSV ile içe aktarma her zaman açıktır."
        )

    def set_city(self, city_id: Optional[str]) -> None:
        """Kayıtlı il kodunu combo'da seçer. Kod listede yoksa (il dosyası okunamadı) sessizce
        "(seçilmedi)"ye düşüp bir sonraki Kaydet'te değeri SİLMEMEK için geçici bir satır eklenir."""
        index = self.city_combo.findData(city_id)
        if index < 0 and city_id is not None:
            self.city_combo.addItem(f"{city_id} (il listesi okunamadı)", city_id)
            index = self.city_combo.count() - 1
        self.city_combo.setCurrentIndex(max(index, 0))

    def selected_countries(self) -> list[str]:
        return [
            self.country_list.item(i).data(Qt.UserRole)
            for i in range(self.country_list.count())
            if self.country_list.item(i).checkState() == Qt.Checked
        ]

    def city_queue(self) -> list[str]:
        """Kutudaki plaka kodlarını ayırır; tek haneli "6" → "06". Boş parçalar atılır."""
        codes = []
        for part in self.city_queue_edit.text().replace(";", ",").split(","):
            code = part.strip()
            if not code:
                continue
            codes.append(code.zfill(2) if code.isdigit() else code)
        return codes

    def values(self) -> dict[str, Any]:
        return {
            "autopilot_city": self.city_combo.currentData(),
            "use_osm": self.use_osm_check.isChecked(),
            "autopilot_countries": self.selected_countries(),
            "autopilot_city_queue": self.city_queue(),
        }

    def set_values(self, form: SettingsForm) -> None:
        self.set_city(form.autopilot_city)
        self.use_osm_check.setChecked(form.use_osm)
        self.city_queue_edit.setText(", ".join(form.autopilot_city_queue))
        chosen = set(form.autopilot_countries)
        for i in range(self.country_list.count()):
            item = self.country_list.item(i)
            item.setCheckState(Qt.Checked if item.data(Qt.UserRole) in chosen else Qt.Unchecked)

"""Локальная учебная карточка обращения сервиса «Листок»."""
from dataclasses import dataclass, field
from typing import Any


def example_application_number(field_max_length: int) -> str:
    """Вернуть вымышленный идентификатор, ограниченный длиной учебного поля."""
    if isinstance(field_max_length, bool) or not isinstance(field_max_length, int) or not 3 <= field_max_length <= 256:
        raise ValueError('Допустимая длина учебного поля: 3–256 символов.')
    return 'DEMO-LEAF'[:field_max_length]


@dataclass
class CaseSimulator:
    events: list[dict[str, Any]] = field(default_factory=list)
    finished: bool = False

    def record(self, action: str, **data: str) -> dict[str, Any]:
        if self.finished:
            raise ValueError('Обращение уже завершено')
        required = {
            'save_result': ('topic', 'result'),
            'schedule_callback': ('reason', 'date', 'slot'),
            'send_sms': ('template',),
            'finish': (),
        }
        if action not in required:
            raise ValueError('Неизвестное действие')
        missing = [key for key in required[action] if not isinstance(data.get(key), str) or not data[key].strip()]
        if missing:
            raise ValueError('Не заполнено: ' + ', '.join(missing))
        if action == 'save_result' and data['result'] == 'Принята заявка' and not data.get('application_number', '').strip():
            raise ValueError('Для принятой заявки требуется номер заявки')
        event = {'mode': 'simulation', 'action': action, 'data': dict(data)}
        self.events.append(event)
        if action == 'finish':
            self.finished = True
        return event

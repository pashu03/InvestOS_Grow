"""All ORM models. Importing this package registers every table on Base.metadata."""
from app.models.base import TimestampMixin, gen_uuid  # noqa: F401
from app.models.user import User, UserSession, EmailToken, AuditLog  # noqa: F401
from app.models.broker import BrokerConnection  # noqa: F401
from app.models.market import (  # noqa: F401
    Instrument,
    PriceBar,
    MutualFundScheme,
    MutualFundConstituent,
    CorporateAction,
    NewsArticle,
)
from app.models.portfolio import Holding, Transaction, PortfolioSnapshot, SIP, HealthScoreHistory  # noqa: F401
from app.models.watch import Watchlist, WatchlistItem, PriceAlert  # noqa: F401
from app.models.orders import Order, RebalanceProposal  # noqa: F401
from app.models.goals import Goal  # noqa: F401
from app.models.notifications import Notification  # noqa: F401
from app.models.ai import AIConversation, AIMessage  # noqa: F401

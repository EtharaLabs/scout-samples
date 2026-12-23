"""Worker Task Consumer Bootstep."""

from __future__ import annotations

from kombu.common import QoS, ignore_errors

from celery import bootsteps
from celery.utils.log import get_logger
from celery.utils.quorum_queues import detect_quorum_queues
from celery.worker import state

from .mingle import Mingle

__all__ = ('Tasks',)


logger = get_logger(__name__)
debug = logger.debug


class Tasks(bootsteps.StartStopStep):
    """Bootstep starting the task message consumer."""

    requires = (Mingle,)

    def __init__(self, c, **kwargs):
        c.task_consumer = c.qos = None
        super().__init__(c, **kwargs)

    def start(self, c):
        """Start task consumer."""
        c.update_strategies()

        qos_global = self.qos_global(c)

        # set initial prefetch count
        c.connection.default_channel.basic_qos(
            0, c.initial_prefetch_count, qos_global,
        )

        c.task_consumer = c.app.amqp.TaskConsumer(
            c.connection, on_decode_error=c.on_decode_error,
        )

        def set_prefetch_count(prefetch_count):
            return c.task_consumer.qos(
                prefetch_count=prefetch_count,
                apply_global=qos_global,
            )
        c.qos = QoS(set_prefetch_count, c.initial_prefetch_count,
                    max_prefetch=self.max_prefetch(c))

        if c.app.conf.worker_disable_prefetch:
            self.disable_prefetch(c)

    def max_prefetch(self, c) -> int | None:
        """Return the maximum prefetch count of the worker.

        The prefetch count is incremented for every ETA/countdown task the
        worker holds in memory, so it is capped when the
        :setting:`worker_eta_task_limit` setting is set to limit the amount
        of such tasks the worker may hold at once.

        Returns:
            The maximum prefetch count, or :const:`None` when the prefetch
            count is unbounded.
        """
        eta_task_limit = c.app.conf.worker_eta_task_limit
        if not isinstance(eta_task_limit, int):
            # The setting is unset, so the prefetch count is unbounded.
            return None
        return c.initial_prefetch_count + max(eta_task_limit, 0)

    def disable_prefetch(self, c) -> None:
        """Make sure the worker doesn't fetch messages it cannot execute.

        Enabled with the :setting:`worker_disable_prefetch` setting.  Only
        the Redis broker implements the client side prefetching this works
        around, so the setting is ignored for every other broker.
        """
        if c.connection.transport.driver_type != 'redis':
            return

        qos = c.connection.default_channel.qos
        can_consume = qos.can_consume

        def can_consume_when_not_prefetching() -> bool:
            # Only consume a message when the worker is able to execute it
            # right away.
            if len(state.reserved_requests) >= self.max_in_flight(c):
                return False
            return can_consume()

        qos.can_consume = can_consume_when_not_prefetching

    def max_in_flight(self, c) -> int:
        """Return how many messages the worker may hold at the same time.

        The worker should never hold more messages than it is able to
        execute, which is bound by the maximum concurrency of the autoscaler
        (when autoscaling is used) and by the prefetch count negotiated with
        the broker, which limits the number of reserved requests.
        """
        controller = getattr(c, 'controller', None)
        autoscaler = getattr(controller, 'autoscaler', None)
        if autoscaler is not None:
            # The pool may still grow, so the maximum concurrency of the
            # autoscaler is what the worker is able to execute.
            max_concurrency = getattr(autoscaler, 'max_concurrency', None)
        else:
            max_concurrency = getattr(c.pool, 'num_processes', None)

        limits = [
            limit for limit in (max_concurrency, c.initial_prefetch_count)
            if isinstance(limit, int) and limit > 0
        ]
        return min(limits) if limits else 1

    def stop(self, c):
        """Stop task consumer."""
        if c.task_consumer:
            debug('Canceling task consumer...')
            ignore_errors(c, c.task_consumer.cancel)

    def shutdown(self, c):
        """Shutdown task consumer."""
        if c.task_consumer:
            self.stop(c)
            debug('Closing consumer channel...')
            ignore_errors(c, c.task_consumer.close)
            c.task_consumer = None

    def info(self, c):
        """Return task consumer info."""
        return {'prefetch_count': c.qos.value if c.qos else 'N/A'}

    def qos_global(self, c) -> bool:
        """Determine if global QoS should be applied.

        Additional information:
            https://www.rabbitmq.com/docs/consumer-prefetch
            https://www.rabbitmq.com/docs/quorum-queues#global-qos
        """
        # - RabbitMQ 3.3 completely redefines how basic_qos works...
        # This will detect if the new qos semantics is in effect,
        # and if so make sure the 'apply_global' flag is set on qos updates.
        qos_global = not c.connection.qos_semantics_matches_spec

        if c.app.conf.worker_detect_quorum_queues:
            using_quorum_queues, qname = detect_quorum_queues(c.app, c.connection.transport.driver_type)

            if using_quorum_queues:
                qos_global = False
                logger.info("Global QoS is disabled. Prefetch count in now static.")

        return qos_global

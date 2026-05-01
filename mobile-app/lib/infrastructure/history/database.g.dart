// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'database.dart';

// ignore_for_file: type=lint
class $HistoryTableTable extends HistoryTable
    with TableInfo<$HistoryTableTable, HistoryRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $HistoryTableTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _authReqIdMeta =
      const VerificationMeta('authReqId');
  @override
  late final GeneratedColumn<String> authReqId = GeneratedColumn<String>(
      'auth_req_id', aliasedName, false,
      type: DriftSqlType.string, requiredDuringInsert: true);
  static const VerificationMeta _decidedAtMeta =
      const VerificationMeta('decidedAt');
  @override
  late final GeneratedColumn<DateTime> decidedAt = GeneratedColumn<DateTime>(
      'decided_at', aliasedName, false,
      type: DriftSqlType.dateTime, requiredDuringInsert: true);
  static const VerificationMeta _decisionMeta =
      const VerificationMeta('decision');
  @override
  late final GeneratedColumn<String> decision = GeneratedColumn<String>(
      'decision', aliasedName, false,
      type: DriftSqlType.string, requiredDuringInsert: true);
  static const VerificationMeta _agentDisplayNameMeta =
      const VerificationMeta('agentDisplayName');
  @override
  late final GeneratedColumn<String> agentDisplayName = GeneratedColumn<String>(
      'agent_display_name', aliasedName, false,
      type: DriftSqlType.string, requiredDuringInsert: true);
  static const VerificationMeta _actionNameMeta =
      const VerificationMeta('actionName');
  @override
  late final GeneratedColumn<String> actionName = GeneratedColumn<String>(
      'action_name', aliasedName, false,
      type: DriftSqlType.string, requiredDuringInsert: true);
  static const VerificationMeta _actionDisplayNameMeta =
      const VerificationMeta('actionDisplayName');
  @override
  late final GeneratedColumn<String> actionDisplayName =
      GeneratedColumn<String>('action_display_name', aliasedName, false,
          type: DriftSqlType.string, requiredDuringInsert: true);
  static const VerificationMeta _riskTierMeta =
      const VerificationMeta('riskTier');
  @override
  late final GeneratedColumn<String> riskTier = GeneratedColumn<String>(
      'risk_tier', aliasedName, false,
      type: DriftSqlType.string, requiredDuringInsert: true);
  static const VerificationMeta _bindingMessageMeta =
      const VerificationMeta('bindingMessage');
  @override
  late final GeneratedColumn<String> bindingMessage = GeneratedColumn<String>(
      'binding_message', aliasedName, false,
      type: DriftSqlType.string, requiredDuringInsert: true);
  static const VerificationMeta _resourceJsonMeta =
      const VerificationMeta('resourceJson');
  @override
  late final GeneratedColumn<String> resourceJson = GeneratedColumn<String>(
      'resource_json', aliasedName, false,
      type: DriftSqlType.string, requiredDuringInsert: true);
  static const VerificationMeta _expiredMeta =
      const VerificationMeta('expired');
  @override
  late final GeneratedColumn<bool> expired = GeneratedColumn<bool>(
      'expired', aliasedName, false,
      type: DriftSqlType.bool,
      requiredDuringInsert: false,
      defaultConstraints:
          GeneratedColumn.constraintIsAlways('CHECK ("expired" IN (0, 1))'),
      defaultValue: const Constant(false));
  static const VerificationMeta _serverAcceptedMeta =
      const VerificationMeta('serverAccepted');
  @override
  late final GeneratedColumn<bool> serverAccepted = GeneratedColumn<bool>(
      'server_accepted', aliasedName, false,
      type: DriftSqlType.bool,
      requiredDuringInsert: false,
      defaultConstraints: GeneratedColumn.constraintIsAlways(
          'CHECK ("server_accepted" IN (0, 1))'),
      defaultValue: const Constant(true));
  @override
  List<GeneratedColumn> get $columns => [
        authReqId,
        decidedAt,
        decision,
        agentDisplayName,
        actionName,
        actionDisplayName,
        riskTier,
        bindingMessage,
        resourceJson,
        expired,
        serverAccepted
      ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'history_table';
  @override
  VerificationContext validateIntegrity(Insertable<HistoryRow> instance,
      {bool isInserting = false}) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('auth_req_id')) {
      context.handle(
          _authReqIdMeta,
          authReqId.isAcceptableOrUnknown(
              data['auth_req_id']!, _authReqIdMeta));
    } else if (isInserting) {
      context.missing(_authReqIdMeta);
    }
    if (data.containsKey('decided_at')) {
      context.handle(_decidedAtMeta,
          decidedAt.isAcceptableOrUnknown(data['decided_at']!, _decidedAtMeta));
    } else if (isInserting) {
      context.missing(_decidedAtMeta);
    }
    if (data.containsKey('decision')) {
      context.handle(_decisionMeta,
          decision.isAcceptableOrUnknown(data['decision']!, _decisionMeta));
    } else if (isInserting) {
      context.missing(_decisionMeta);
    }
    if (data.containsKey('agent_display_name')) {
      context.handle(
          _agentDisplayNameMeta,
          agentDisplayName.isAcceptableOrUnknown(
              data['agent_display_name']!, _agentDisplayNameMeta));
    } else if (isInserting) {
      context.missing(_agentDisplayNameMeta);
    }
    if (data.containsKey('action_name')) {
      context.handle(
          _actionNameMeta,
          actionName.isAcceptableOrUnknown(
              data['action_name']!, _actionNameMeta));
    } else if (isInserting) {
      context.missing(_actionNameMeta);
    }
    if (data.containsKey('action_display_name')) {
      context.handle(
          _actionDisplayNameMeta,
          actionDisplayName.isAcceptableOrUnknown(
              data['action_display_name']!, _actionDisplayNameMeta));
    } else if (isInserting) {
      context.missing(_actionDisplayNameMeta);
    }
    if (data.containsKey('risk_tier')) {
      context.handle(_riskTierMeta,
          riskTier.isAcceptableOrUnknown(data['risk_tier']!, _riskTierMeta));
    } else if (isInserting) {
      context.missing(_riskTierMeta);
    }
    if (data.containsKey('binding_message')) {
      context.handle(
          _bindingMessageMeta,
          bindingMessage.isAcceptableOrUnknown(
              data['binding_message']!, _bindingMessageMeta));
    } else if (isInserting) {
      context.missing(_bindingMessageMeta);
    }
    if (data.containsKey('resource_json')) {
      context.handle(
          _resourceJsonMeta,
          resourceJson.isAcceptableOrUnknown(
              data['resource_json']!, _resourceJsonMeta));
    } else if (isInserting) {
      context.missing(_resourceJsonMeta);
    }
    if (data.containsKey('expired')) {
      context.handle(_expiredMeta,
          expired.isAcceptableOrUnknown(data['expired']!, _expiredMeta));
    }
    if (data.containsKey('server_accepted')) {
      context.handle(
          _serverAcceptedMeta,
          serverAccepted.isAcceptableOrUnknown(
              data['server_accepted']!, _serverAcceptedMeta));
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {authReqId};
  @override
  HistoryRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return HistoryRow(
      authReqId: attachedDatabase.typeMapping
          .read(DriftSqlType.string, data['${effectivePrefix}auth_req_id'])!,
      decidedAt: attachedDatabase.typeMapping
          .read(DriftSqlType.dateTime, data['${effectivePrefix}decided_at'])!,
      decision: attachedDatabase.typeMapping
          .read(DriftSqlType.string, data['${effectivePrefix}decision'])!,
      agentDisplayName: attachedDatabase.typeMapping.read(
          DriftSqlType.string, data['${effectivePrefix}agent_display_name'])!,
      actionName: attachedDatabase.typeMapping
          .read(DriftSqlType.string, data['${effectivePrefix}action_name'])!,
      actionDisplayName: attachedDatabase.typeMapping.read(
          DriftSqlType.string, data['${effectivePrefix}action_display_name'])!,
      riskTier: attachedDatabase.typeMapping
          .read(DriftSqlType.string, data['${effectivePrefix}risk_tier'])!,
      bindingMessage: attachedDatabase.typeMapping.read(
          DriftSqlType.string, data['${effectivePrefix}binding_message'])!,
      resourceJson: attachedDatabase.typeMapping
          .read(DriftSqlType.string, data['${effectivePrefix}resource_json'])!,
      expired: attachedDatabase.typeMapping
          .read(DriftSqlType.bool, data['${effectivePrefix}expired'])!,
      serverAccepted: attachedDatabase.typeMapping
          .read(DriftSqlType.bool, data['${effectivePrefix}server_accepted'])!,
    );
  }

  @override
  $HistoryTableTable createAlias(String alias) {
    return $HistoryTableTable(attachedDatabase, alias);
  }
}

class HistoryRow extends DataClass implements Insertable<HistoryRow> {
  final String authReqId;
  final DateTime decidedAt;
  final String decision;
  final String agentDisplayName;
  final String actionName;
  final String actionDisplayName;
  final String riskTier;
  final String bindingMessage;
  final String resourceJson;
  final bool expired;
  final bool serverAccepted;
  const HistoryRow(
      {required this.authReqId,
      required this.decidedAt,
      required this.decision,
      required this.agentDisplayName,
      required this.actionName,
      required this.actionDisplayName,
      required this.riskTier,
      required this.bindingMessage,
      required this.resourceJson,
      required this.expired,
      required this.serverAccepted});
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['auth_req_id'] = Variable<String>(authReqId);
    map['decided_at'] = Variable<DateTime>(decidedAt);
    map['decision'] = Variable<String>(decision);
    map['agent_display_name'] = Variable<String>(agentDisplayName);
    map['action_name'] = Variable<String>(actionName);
    map['action_display_name'] = Variable<String>(actionDisplayName);
    map['risk_tier'] = Variable<String>(riskTier);
    map['binding_message'] = Variable<String>(bindingMessage);
    map['resource_json'] = Variable<String>(resourceJson);
    map['expired'] = Variable<bool>(expired);
    map['server_accepted'] = Variable<bool>(serverAccepted);
    return map;
  }

  HistoryRowCompanion toCompanion(bool nullToAbsent) {
    return HistoryRowCompanion(
      authReqId: Value(authReqId),
      decidedAt: Value(decidedAt),
      decision: Value(decision),
      agentDisplayName: Value(agentDisplayName),
      actionName: Value(actionName),
      actionDisplayName: Value(actionDisplayName),
      riskTier: Value(riskTier),
      bindingMessage: Value(bindingMessage),
      resourceJson: Value(resourceJson),
      expired: Value(expired),
      serverAccepted: Value(serverAccepted),
    );
  }

  factory HistoryRow.fromJson(Map<String, dynamic> json,
      {ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return HistoryRow(
      authReqId: serializer.fromJson<String>(json['authReqId']),
      decidedAt: serializer.fromJson<DateTime>(json['decidedAt']),
      decision: serializer.fromJson<String>(json['decision']),
      agentDisplayName: serializer.fromJson<String>(json['agentDisplayName']),
      actionName: serializer.fromJson<String>(json['actionName']),
      actionDisplayName: serializer.fromJson<String>(json['actionDisplayName']),
      riskTier: serializer.fromJson<String>(json['riskTier']),
      bindingMessage: serializer.fromJson<String>(json['bindingMessage']),
      resourceJson: serializer.fromJson<String>(json['resourceJson']),
      expired: serializer.fromJson<bool>(json['expired']),
      serverAccepted: serializer.fromJson<bool>(json['serverAccepted']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'authReqId': serializer.toJson<String>(authReqId),
      'decidedAt': serializer.toJson<DateTime>(decidedAt),
      'decision': serializer.toJson<String>(decision),
      'agentDisplayName': serializer.toJson<String>(agentDisplayName),
      'actionName': serializer.toJson<String>(actionName),
      'actionDisplayName': serializer.toJson<String>(actionDisplayName),
      'riskTier': serializer.toJson<String>(riskTier),
      'bindingMessage': serializer.toJson<String>(bindingMessage),
      'resourceJson': serializer.toJson<String>(resourceJson),
      'expired': serializer.toJson<bool>(expired),
      'serverAccepted': serializer.toJson<bool>(serverAccepted),
    };
  }

  HistoryRow copyWith(
          {String? authReqId,
          DateTime? decidedAt,
          String? decision,
          String? agentDisplayName,
          String? actionName,
          String? actionDisplayName,
          String? riskTier,
          String? bindingMessage,
          String? resourceJson,
          bool? expired,
          bool? serverAccepted}) =>
      HistoryRow(
        authReqId: authReqId ?? this.authReqId,
        decidedAt: decidedAt ?? this.decidedAt,
        decision: decision ?? this.decision,
        agentDisplayName: agentDisplayName ?? this.agentDisplayName,
        actionName: actionName ?? this.actionName,
        actionDisplayName: actionDisplayName ?? this.actionDisplayName,
        riskTier: riskTier ?? this.riskTier,
        bindingMessage: bindingMessage ?? this.bindingMessage,
        resourceJson: resourceJson ?? this.resourceJson,
        expired: expired ?? this.expired,
        serverAccepted: serverAccepted ?? this.serverAccepted,
      );
  HistoryRow copyWithCompanion(HistoryRowCompanion data) {
    return HistoryRow(
      authReqId: data.authReqId.present ? data.authReqId.value : this.authReqId,
      decidedAt: data.decidedAt.present ? data.decidedAt.value : this.decidedAt,
      decision: data.decision.present ? data.decision.value : this.decision,
      agentDisplayName: data.agentDisplayName.present
          ? data.agentDisplayName.value
          : this.agentDisplayName,
      actionName:
          data.actionName.present ? data.actionName.value : this.actionName,
      actionDisplayName: data.actionDisplayName.present
          ? data.actionDisplayName.value
          : this.actionDisplayName,
      riskTier: data.riskTier.present ? data.riskTier.value : this.riskTier,
      bindingMessage: data.bindingMessage.present
          ? data.bindingMessage.value
          : this.bindingMessage,
      resourceJson: data.resourceJson.present
          ? data.resourceJson.value
          : this.resourceJson,
      expired: data.expired.present ? data.expired.value : this.expired,
      serverAccepted: data.serverAccepted.present
          ? data.serverAccepted.value
          : this.serverAccepted,
    );
  }

  @override
  String toString() {
    return (StringBuffer('HistoryRow(')
          ..write('authReqId: $authReqId, ')
          ..write('decidedAt: $decidedAt, ')
          ..write('decision: $decision, ')
          ..write('agentDisplayName: $agentDisplayName, ')
          ..write('actionName: $actionName, ')
          ..write('actionDisplayName: $actionDisplayName, ')
          ..write('riskTier: $riskTier, ')
          ..write('bindingMessage: $bindingMessage, ')
          ..write('resourceJson: $resourceJson, ')
          ..write('expired: $expired, ')
          ..write('serverAccepted: $serverAccepted')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
      authReqId,
      decidedAt,
      decision,
      agentDisplayName,
      actionName,
      actionDisplayName,
      riskTier,
      bindingMessage,
      resourceJson,
      expired,
      serverAccepted);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is HistoryRow &&
          other.authReqId == this.authReqId &&
          other.decidedAt == this.decidedAt &&
          other.decision == this.decision &&
          other.agentDisplayName == this.agentDisplayName &&
          other.actionName == this.actionName &&
          other.actionDisplayName == this.actionDisplayName &&
          other.riskTier == this.riskTier &&
          other.bindingMessage == this.bindingMessage &&
          other.resourceJson == this.resourceJson &&
          other.expired == this.expired &&
          other.serverAccepted == this.serverAccepted);
}

class HistoryRowCompanion extends UpdateCompanion<HistoryRow> {
  final Value<String> authReqId;
  final Value<DateTime> decidedAt;
  final Value<String> decision;
  final Value<String> agentDisplayName;
  final Value<String> actionName;
  final Value<String> actionDisplayName;
  final Value<String> riskTier;
  final Value<String> bindingMessage;
  final Value<String> resourceJson;
  final Value<bool> expired;
  final Value<bool> serverAccepted;
  final Value<int> rowid;
  const HistoryRowCompanion({
    this.authReqId = const Value.absent(),
    this.decidedAt = const Value.absent(),
    this.decision = const Value.absent(),
    this.agentDisplayName = const Value.absent(),
    this.actionName = const Value.absent(),
    this.actionDisplayName = const Value.absent(),
    this.riskTier = const Value.absent(),
    this.bindingMessage = const Value.absent(),
    this.resourceJson = const Value.absent(),
    this.expired = const Value.absent(),
    this.serverAccepted = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  HistoryRowCompanion.insert({
    required String authReqId,
    required DateTime decidedAt,
    required String decision,
    required String agentDisplayName,
    required String actionName,
    required String actionDisplayName,
    required String riskTier,
    required String bindingMessage,
    required String resourceJson,
    this.expired = const Value.absent(),
    this.serverAccepted = const Value.absent(),
    this.rowid = const Value.absent(),
  })  : authReqId = Value(authReqId),
        decidedAt = Value(decidedAt),
        decision = Value(decision),
        agentDisplayName = Value(agentDisplayName),
        actionName = Value(actionName),
        actionDisplayName = Value(actionDisplayName),
        riskTier = Value(riskTier),
        bindingMessage = Value(bindingMessage),
        resourceJson = Value(resourceJson);
  static Insertable<HistoryRow> custom({
    Expression<String>? authReqId,
    Expression<DateTime>? decidedAt,
    Expression<String>? decision,
    Expression<String>? agentDisplayName,
    Expression<String>? actionName,
    Expression<String>? actionDisplayName,
    Expression<String>? riskTier,
    Expression<String>? bindingMessage,
    Expression<String>? resourceJson,
    Expression<bool>? expired,
    Expression<bool>? serverAccepted,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (authReqId != null) 'auth_req_id': authReqId,
      if (decidedAt != null) 'decided_at': decidedAt,
      if (decision != null) 'decision': decision,
      if (agentDisplayName != null) 'agent_display_name': agentDisplayName,
      if (actionName != null) 'action_name': actionName,
      if (actionDisplayName != null) 'action_display_name': actionDisplayName,
      if (riskTier != null) 'risk_tier': riskTier,
      if (bindingMessage != null) 'binding_message': bindingMessage,
      if (resourceJson != null) 'resource_json': resourceJson,
      if (expired != null) 'expired': expired,
      if (serverAccepted != null) 'server_accepted': serverAccepted,
      if (rowid != null) 'rowid': rowid,
    });
  }

  HistoryRowCompanion copyWith(
      {Value<String>? authReqId,
      Value<DateTime>? decidedAt,
      Value<String>? decision,
      Value<String>? agentDisplayName,
      Value<String>? actionName,
      Value<String>? actionDisplayName,
      Value<String>? riskTier,
      Value<String>? bindingMessage,
      Value<String>? resourceJson,
      Value<bool>? expired,
      Value<bool>? serverAccepted,
      Value<int>? rowid}) {
    return HistoryRowCompanion(
      authReqId: authReqId ?? this.authReqId,
      decidedAt: decidedAt ?? this.decidedAt,
      decision: decision ?? this.decision,
      agentDisplayName: agentDisplayName ?? this.agentDisplayName,
      actionName: actionName ?? this.actionName,
      actionDisplayName: actionDisplayName ?? this.actionDisplayName,
      riskTier: riskTier ?? this.riskTier,
      bindingMessage: bindingMessage ?? this.bindingMessage,
      resourceJson: resourceJson ?? this.resourceJson,
      expired: expired ?? this.expired,
      serverAccepted: serverAccepted ?? this.serverAccepted,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (authReqId.present) {
      map['auth_req_id'] = Variable<String>(authReqId.value);
    }
    if (decidedAt.present) {
      map['decided_at'] = Variable<DateTime>(decidedAt.value);
    }
    if (decision.present) {
      map['decision'] = Variable<String>(decision.value);
    }
    if (agentDisplayName.present) {
      map['agent_display_name'] = Variable<String>(agentDisplayName.value);
    }
    if (actionName.present) {
      map['action_name'] = Variable<String>(actionName.value);
    }
    if (actionDisplayName.present) {
      map['action_display_name'] = Variable<String>(actionDisplayName.value);
    }
    if (riskTier.present) {
      map['risk_tier'] = Variable<String>(riskTier.value);
    }
    if (bindingMessage.present) {
      map['binding_message'] = Variable<String>(bindingMessage.value);
    }
    if (resourceJson.present) {
      map['resource_json'] = Variable<String>(resourceJson.value);
    }
    if (expired.present) {
      map['expired'] = Variable<bool>(expired.value);
    }
    if (serverAccepted.present) {
      map['server_accepted'] = Variable<bool>(serverAccepted.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('HistoryRowCompanion(')
          ..write('authReqId: $authReqId, ')
          ..write('decidedAt: $decidedAt, ')
          ..write('decision: $decision, ')
          ..write('agentDisplayName: $agentDisplayName, ')
          ..write('actionName: $actionName, ')
          ..write('actionDisplayName: $actionDisplayName, ')
          ..write('riskTier: $riskTier, ')
          ..write('bindingMessage: $bindingMessage, ')
          ..write('resourceJson: $resourceJson, ')
          ..write('expired: $expired, ')
          ..write('serverAccepted: $serverAccepted, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

abstract class _$AppDatabase extends GeneratedDatabase {
  _$AppDatabase(QueryExecutor e) : super(e);
  $AppDatabaseManager get managers => $AppDatabaseManager(this);
  late final $HistoryTableTable historyTable = $HistoryTableTable(this);
  @override
  Iterable<TableInfo<Table, Object?>> get allTables =>
      allSchemaEntities.whereType<TableInfo<Table, Object?>>();
  @override
  List<DatabaseSchemaEntity> get allSchemaEntities => [historyTable];
  @override
  DriftDatabaseOptions get options =>
      const DriftDatabaseOptions(storeDateTimeAsText: true);
}

typedef $$HistoryTableTableCreateCompanionBuilder = HistoryRowCompanion
    Function({
  required String authReqId,
  required DateTime decidedAt,
  required String decision,
  required String agentDisplayName,
  required String actionName,
  required String actionDisplayName,
  required String riskTier,
  required String bindingMessage,
  required String resourceJson,
  Value<bool> expired,
  Value<bool> serverAccepted,
  Value<int> rowid,
});
typedef $$HistoryTableTableUpdateCompanionBuilder = HistoryRowCompanion
    Function({
  Value<String> authReqId,
  Value<DateTime> decidedAt,
  Value<String> decision,
  Value<String> agentDisplayName,
  Value<String> actionName,
  Value<String> actionDisplayName,
  Value<String> riskTier,
  Value<String> bindingMessage,
  Value<String> resourceJson,
  Value<bool> expired,
  Value<bool> serverAccepted,
  Value<int> rowid,
});

class $$HistoryTableTableFilterComposer
    extends Composer<_$AppDatabase, $HistoryTableTable> {
  $$HistoryTableTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get authReqId => $composableBuilder(
      column: $table.authReqId, builder: (column) => ColumnFilters(column));

  ColumnFilters<DateTime> get decidedAt => $composableBuilder(
      column: $table.decidedAt, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get decision => $composableBuilder(
      column: $table.decision, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get agentDisplayName => $composableBuilder(
      column: $table.agentDisplayName,
      builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get actionName => $composableBuilder(
      column: $table.actionName, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get actionDisplayName => $composableBuilder(
      column: $table.actionDisplayName,
      builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get riskTier => $composableBuilder(
      column: $table.riskTier, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get bindingMessage => $composableBuilder(
      column: $table.bindingMessage,
      builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get resourceJson => $composableBuilder(
      column: $table.resourceJson, builder: (column) => ColumnFilters(column));

  ColumnFilters<bool> get expired => $composableBuilder(
      column: $table.expired, builder: (column) => ColumnFilters(column));

  ColumnFilters<bool> get serverAccepted => $composableBuilder(
      column: $table.serverAccepted,
      builder: (column) => ColumnFilters(column));
}

class $$HistoryTableTableOrderingComposer
    extends Composer<_$AppDatabase, $HistoryTableTable> {
  $$HistoryTableTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get authReqId => $composableBuilder(
      column: $table.authReqId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<DateTime> get decidedAt => $composableBuilder(
      column: $table.decidedAt, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get decision => $composableBuilder(
      column: $table.decision, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get agentDisplayName => $composableBuilder(
      column: $table.agentDisplayName,
      builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get actionName => $composableBuilder(
      column: $table.actionName, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get actionDisplayName => $composableBuilder(
      column: $table.actionDisplayName,
      builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get riskTier => $composableBuilder(
      column: $table.riskTier, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get bindingMessage => $composableBuilder(
      column: $table.bindingMessage,
      builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get resourceJson => $composableBuilder(
      column: $table.resourceJson,
      builder: (column) => ColumnOrderings(column));

  ColumnOrderings<bool> get expired => $composableBuilder(
      column: $table.expired, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<bool> get serverAccepted => $composableBuilder(
      column: $table.serverAccepted,
      builder: (column) => ColumnOrderings(column));
}

class $$HistoryTableTableAnnotationComposer
    extends Composer<_$AppDatabase, $HistoryTableTable> {
  $$HistoryTableTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get authReqId =>
      $composableBuilder(column: $table.authReqId, builder: (column) => column);

  GeneratedColumn<DateTime> get decidedAt =>
      $composableBuilder(column: $table.decidedAt, builder: (column) => column);

  GeneratedColumn<String> get decision =>
      $composableBuilder(column: $table.decision, builder: (column) => column);

  GeneratedColumn<String> get agentDisplayName => $composableBuilder(
      column: $table.agentDisplayName, builder: (column) => column);

  GeneratedColumn<String> get actionName => $composableBuilder(
      column: $table.actionName, builder: (column) => column);

  GeneratedColumn<String> get actionDisplayName => $composableBuilder(
      column: $table.actionDisplayName, builder: (column) => column);

  GeneratedColumn<String> get riskTier =>
      $composableBuilder(column: $table.riskTier, builder: (column) => column);

  GeneratedColumn<String> get bindingMessage => $composableBuilder(
      column: $table.bindingMessage, builder: (column) => column);

  GeneratedColumn<String> get resourceJson => $composableBuilder(
      column: $table.resourceJson, builder: (column) => column);

  GeneratedColumn<bool> get expired =>
      $composableBuilder(column: $table.expired, builder: (column) => column);

  GeneratedColumn<bool> get serverAccepted => $composableBuilder(
      column: $table.serverAccepted, builder: (column) => column);
}

class $$HistoryTableTableTableManager extends RootTableManager<
    _$AppDatabase,
    $HistoryTableTable,
    HistoryRow,
    $$HistoryTableTableFilterComposer,
    $$HistoryTableTableOrderingComposer,
    $$HistoryTableTableAnnotationComposer,
    $$HistoryTableTableCreateCompanionBuilder,
    $$HistoryTableTableUpdateCompanionBuilder,
    (HistoryRow, BaseReferences<_$AppDatabase, $HistoryTableTable, HistoryRow>),
    HistoryRow,
    PrefetchHooks Function()> {
  $$HistoryTableTableTableManager(_$AppDatabase db, $HistoryTableTable table)
      : super(TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$HistoryTableTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$HistoryTableTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$HistoryTableTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback: ({
            Value<String> authReqId = const Value.absent(),
            Value<DateTime> decidedAt = const Value.absent(),
            Value<String> decision = const Value.absent(),
            Value<String> agentDisplayName = const Value.absent(),
            Value<String> actionName = const Value.absent(),
            Value<String> actionDisplayName = const Value.absent(),
            Value<String> riskTier = const Value.absent(),
            Value<String> bindingMessage = const Value.absent(),
            Value<String> resourceJson = const Value.absent(),
            Value<bool> expired = const Value.absent(),
            Value<bool> serverAccepted = const Value.absent(),
            Value<int> rowid = const Value.absent(),
          }) =>
              HistoryRowCompanion(
            authReqId: authReqId,
            decidedAt: decidedAt,
            decision: decision,
            agentDisplayName: agentDisplayName,
            actionName: actionName,
            actionDisplayName: actionDisplayName,
            riskTier: riskTier,
            bindingMessage: bindingMessage,
            resourceJson: resourceJson,
            expired: expired,
            serverAccepted: serverAccepted,
            rowid: rowid,
          ),
          createCompanionCallback: ({
            required String authReqId,
            required DateTime decidedAt,
            required String decision,
            required String agentDisplayName,
            required String actionName,
            required String actionDisplayName,
            required String riskTier,
            required String bindingMessage,
            required String resourceJson,
            Value<bool> expired = const Value.absent(),
            Value<bool> serverAccepted = const Value.absent(),
            Value<int> rowid = const Value.absent(),
          }) =>
              HistoryRowCompanion.insert(
            authReqId: authReqId,
            decidedAt: decidedAt,
            decision: decision,
            agentDisplayName: agentDisplayName,
            actionName: actionName,
            actionDisplayName: actionDisplayName,
            riskTier: riskTier,
            bindingMessage: bindingMessage,
            resourceJson: resourceJson,
            expired: expired,
            serverAccepted: serverAccepted,
            rowid: rowid,
          ),
          withReferenceMapper: (p0) => p0
              .map((e) => (e.readTable(table), BaseReferences(db, table, e)))
              .toList(),
          prefetchHooksCallback: null,
        ));
}

typedef $$HistoryTableTableProcessedTableManager = ProcessedTableManager<
    _$AppDatabase,
    $HistoryTableTable,
    HistoryRow,
    $$HistoryTableTableFilterComposer,
    $$HistoryTableTableOrderingComposer,
    $$HistoryTableTableAnnotationComposer,
    $$HistoryTableTableCreateCompanionBuilder,
    $$HistoryTableTableUpdateCompanionBuilder,
    (HistoryRow, BaseReferences<_$AppDatabase, $HistoryTableTable, HistoryRow>),
    HistoryRow,
    PrefetchHooks Function()>;

class $AppDatabaseManager {
  final _$AppDatabase _db;
  $AppDatabaseManager(this._db);
  $$HistoryTableTableTableManager get historyTable =>
      $$HistoryTableTableTableManager(_db, _db.historyTable);
}

<template>
  <main class="admin-panel">
    <section class="admin-panel__heading">
      <p class="admin-panel__eyebrow">Администрирование</p>
      <h1 class="admin-panel__title">Панель контроля T-Prepare</h1>
      <button class="admin-panel__button admin-panel__button--dark" @click="exportBackup">
        Резервная копия
      </button>
    </section>

    <p v-if="errorMessage" class="admin-panel__error">{{ errorMessage }}</p>

    <section class="admin-panel__stats">
      <article v-for="item in statItems" :key="item.label" class="admin-panel__stat">
        <span class="admin-panel__stat-value">{{ item.value }}</span>
        <span class="admin-panel__stat-label">{{ item.label }}</span>
      </article>
    </section>

    <section class="admin-panel__section">
      <div class="admin-panel__section-head">
        <h2>Пользователи</h2>
        <button class="admin-panel__button" @click="loadAdminData">Обновить</button>
      </div>
      <div class="admin-panel__table-wrap">
        <table class="admin-panel__table">
          <thead>
            <tr>
              <th>Имя</th>
              <th>Email</th>
              <th>Роль</th>
              <th>Статус</th>
              <th>Дата регистрации</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="user in users" :key="user.id">
              <td>{{ user.username }}</td>
              <td>{{ user.email }}</td>
              <td>
                <select :value="user.role" @change="changeUserRole(user, $event.target.value)">
                  <option value="student">Пользователь</option>
                  <option value="admin">Администратор</option>
                </select>
              </td>
              <td>
                <label class="admin-panel__toggle">
                  <input
                    type="checkbox"
                    :checked="user.isActive"
                    @change="changeUserStatus(user, $event.target.checked)"
                  >
                  <span>{{ user.isActive ? "Активен" : "Отключен" }}</span>
                </label>
              </td>
              <td>{{ formatDate(user.createdAt) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="admin-panel__grid">
      <div class="admin-panel__section">
        <h2>Блоки вопросов</h2>
        <ul class="admin-panel__list">
          <li v-for="subject in subjects" :key="subject.id">
            <strong>{{ subject.name }}</strong>
            <span>{{ subject.questions?.length || 0 }} вопросов</span>
            <small>{{ subject.source_file_name || subject.sourceFileName || "manual" }}</small>
          </li>
        </ul>
      </div>

      <div class="admin-panel__section">
        <h2>Результаты тестов</h2>
        <ul class="admin-panel__list">
          <li v-for="result in results" :key="result.id">
            <strong>{{ result.subjectName }}</strong>
            <span>{{ result.correctCount }} / {{ result.total }}</span>
            <small>{{ formatDate(result.createdAt) }}</small>
          </li>
        </ul>
      </div>
    </section>

    <section class="admin-panel__section">
      <h2>Журнал событий безопасности</h2>
      <div class="admin-panel__table-wrap">
        <table class="admin-panel__table">
          <thead>
            <tr>
              <th>Дата</th>
              <th>Событие</th>
              <th>Пользователь</th>
              <th>IP</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="record in auditRecords" :key="record.id">
              <td>{{ formatDate(record.created_at || record.createdAt) }}</td>
              <td>{{ record.event }}</td>
              <td>{{ record.user_id || "system" }}</td>
              <td>{{ record.ip || "-" }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </main>
</template>

<script>
import {
  createBackup,
  getAdminOverview,
  getAdminUsers,
  getAuditRecords,
  updateAdminUser,
} from "@/services/security";

export default {
  data() {
    return {
      auditRecords: [],
      errorMessage: "",
      results: [],
      stats: {},
      subjects: [],
      users: [],
    };
  },
  computed: {
    statItems() {
      return [
        { label: "пользователей", value: this.stats.users || 0 },
        { label: "активных", value: this.stats.active_users || 0 },
        { label: "блоков", value: this.stats.subjects || 0 },
        { label: "тестов", value: this.stats.tests || 0 },
        { label: "результатов", value: this.stats.results || 0 },
        { label: "событий", value: this.stats.audit || 0 },
      ];
    },
  },
  methods: {
    formatDate(value) {
      return value ? new Date(value).toLocaleString("ru-RU") : "-";
    },
    async loadAdminData() {
      this.errorMessage = "";
      try {
        const [overview, users, auditRecords] = await Promise.all([
          getAdminOverview(),
          getAdminUsers(),
          getAuditRecords(),
        ]);
        this.stats = overview.stats;
        this.subjects = overview.subjects;
        this.results = overview.results;
        this.users = users;
        this.auditRecords = auditRecords;
      } catch (error) {
        this.errorMessage = error.message || "Не удалось загрузить административные данные.";
      }
    },
    async changeUserRole(user, role) {
      try {
        const updated = await updateAdminUser({ userId: user.id, role });
        this.users = this.users.map((item) => item.id === updated.id ? updated : item);
      } catch (error) {
        this.errorMessage = error.message || "Не удалось изменить роль пользователя.";
        await this.loadAdminData();
      }
    },
    async changeUserStatus(user, isActive) {
      try {
        const updated = await updateAdminUser({ userId: user.id, isActive });
        this.users = this.users.map((item) => item.id === updated.id ? updated : item);
      } catch (error) {
        this.errorMessage = error.message || "Не удалось изменить статус пользователя.";
        await this.loadAdminData();
      }
    },
    async exportBackup() {
      try {
        const backup = await createBackup();
        const blob = new Blob([JSON.stringify(backup, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `tprepare-backup-${new Date().toISOString().slice(0, 10)}.json`;
        link.click();
        URL.revokeObjectURL(url);
      } catch (error) {
        this.errorMessage = error.message || "Не удалось создать резервную копию.";
      }
    },
  },
  mounted() {
    this.loadAdminData();
  },
};
</script>

<style lang="less">
.admin-panel {
  margin-top: 110px;
  padding: 0 120px 60px;
  color: @black;
  font-family: @font3;

  &__heading {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 8px 24px;
    align-items: end;
    margin-bottom: 28px;
  }

  &__eyebrow {
    grid-column: 1 / -1;
    margin: 0;
    color: @gray;
    text-transform: uppercase;
  }

  &__title {
    margin: 0;
    font-family: @font1;
    font-size: 42px;
  }

  &__button {
    min-height: 40px;
    padding: 0 18px;
    background: @yellow;
    border: 0;
    border-radius: 8px;
    color: @black;
    cursor: pointer;
    font-family: @font2;
  }

  &__button--dark {
    background: @black;
    color: @white;
  }

  &__error {
    padding: 14px 18px;
    border-left: 4px solid @dark_orange;
    background: @white;
    color: @dark_orange;
  }

  &__stats {
    display: grid;
    grid-template-columns: repeat(6, minmax(120px, 1fr));
    gap: 12px;
    margin-bottom: 28px;
  }

  &__stat {
    min-height: 84px;
    padding: 16px;
    border-radius: 8px;
    background: @white;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08);
  }

  &__stat-value {
    display: block;
    font-family: @font1;
    font-size: 32px;
  }

  &__stat-label {
    color: @gray;
  }

  &__section {
    margin-bottom: 28px;
    padding: 24px;
    border-radius: 8px;
    background: @white;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08);

    h2 {
      margin: 0 0 18px;
      font-family: @font1;
      font-size: 24px;
    }
  }

  &__section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }

  &__grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 24px;
  }

  &__table-wrap {
    overflow-x: auto;
  }

  &__table {
    width: 100%;
    border-collapse: collapse;

    th,
    td {
      padding: 12px 10px;
      border-bottom: 1px solid @light_gray;
      text-align: left;
      vertical-align: middle;
      white-space: nowrap;
    }

    th {
      font-family: @font2;
      color: @gray;
    }

    select {
      min-width: 150px;
      padding: 8px 10px;
      border: 1px solid @light_gray;
      border-radius: 8px;
      background: @white;
      font-family: @font3;
    }
  }

  &__toggle {
    display: inline-flex;
    gap: 8px;
    align-items: center;
    white-space: nowrap;
  }

  &__list {
    display: grid;
    gap: 12px;
    margin: 0;
    padding: 0;
    list-style: none;

    li {
      display: grid;
      gap: 4px;
      padding-bottom: 12px;
      border-bottom: 1px solid @light_gray;
    }

    span,
    small {
      color: @gray;
    }
  }
}

@media (max-width: 1100px) {
  .admin-panel {
    padding: 0 32px 48px;

    &__stats {
      grid-template-columns: repeat(3, minmax(120px, 1fr));
    }
  }
}

@media (max-width: 760px) {
  .admin-panel {
    padding: 0 18px 36px;

    &__heading,
    &__grid {
      grid-template-columns: 1fr;
    }

    &__stats {
      grid-template-columns: repeat(2, minmax(120px, 1fr));
    }

    &__title {
      font-size: 32px;
    }
  }
}
</style>

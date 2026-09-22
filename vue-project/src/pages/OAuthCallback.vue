<template>
  <main class="oauth-callback">
    <h1 class="oauth-callback__title">Вход через Google</h1>
    <p class="oauth-callback__text">{{ message }}</p>
  </main>
</template>

<script>
import { completeSocialLogin } from "@/services/security";

export default {
  data() {
    return {
      message: "Завершаем авторизацию...",
    };
  },
  async mounted() {
    try {
      await completeSocialLogin();
      this.$router.replace({ name: "personalaccount" });
    } catch (error) {
      this.message = error.message || "Не удалось завершить вход через Google.";
      setTimeout(() => this.$router.replace({ name: "home" }), 2500);
    }
  },
};
</script>

<style lang="less">
.oauth-callback {
  max-width: 480px;
  margin: 80px auto;
  padding: 24px;
  text-align: center;

  &__title {
    font-family: @font1;
    font-size: 28px;
  }

  &__text {
    font-family: @font3;
    font-size: 16px;
  }
}
</style>

<template>
    <div class="exam-page">
      <div class="exam-page__container">
        <h2 class="exam-page__title">{{ subject?.name || 'Тест' }}</h2>
        
        <div v-if="examQuestions.length > 0">
          <div v-for="(question, index) in examQuestions" :key="question.id" class="question">
            <p>{{ question.question }}</p>
  
            <!-- Для каждого варианта ответа создаем radio button с label -->
            <div v-for="(option, idx) in question.options" :key="idx" class="option">
              <input 
                type="radio" 
                :id="`question-${index}-option-${idx}`" 
                :name="`question-${index}`"
                :value="option"
                v-model="answers[index]" 
              />
              <label :for="`question-${index}-option-${idx}`">{{ option }}</label>
            </div>
          </div>
        </div>
        <div v-else-if="loadError" role="alert">
          <p>{{ loadError }}</p>
        </div>
        <div v-else>
          <p>Вопросы не загружены. Пожалуйста, загрузите вопросы.</p>
        </div>
        <div class="exam-page__buttons">
            <button class="check-btn btn" :disabled="!testId || examQuestions.length === 0" @click="checkAnswers">Проверить ответы</button>
            <button class="back-btn btn" @click="goToPersonalAccount">Вернуться</button>
        </div>
        
        <div v-if="result !== null" class="result">
            <p>{{ resultMessage }}</p>
        </div>
      </div>
    </div>
  </template>
  
  <script>
  import { audit, createTest, submitTest } from '@/services/security';

  export default {
    data() {
      return {
        subject: null,
        testId: null,
        examQuestions: [],
        answers: {},  // Модель для сохранения выбранных вариантов
        result:null,
        resultMessage: '',
        loadError: '',
      };
    },
    mounted() {
      this.loadExam();
    },
    methods: {
  async loadExam() {
    this.loadError = '';
    try {
      const test = await createTest(this.$route.query.subjectId);
      this.testId = test.id;
      this.subject = { id: test.subject_id, name: test.subject_name };
      this.examQuestions = test.questions || [];
      audit("test.open", { subjectId: this.subject.id, questionsCount: this.examQuestions.length });
    } catch {
      audit("test.open_failed", { subjectId: this.$route.query.subjectId });
      this.loadError = "Не удалось открыть тест. Вернитесь в личный кабинет и попробуйте снова.";
    }
},

  async checkAnswers() {
    if (!this.testId || this.examQuestions.length === 0) return;
    let correctCount = 0; // Обнуляем счетчик перед каждым запуском теста

    this.examQuestions.forEach((question, index) => {
      // Проверяем, что ответ был выбран
      if (this.answers[index] !== undefined) {
        // Сравниваем выбранный ответ с правильным (первым элементом массива answers)
        if (this.answers[index] === question.correct_answer) {
          correctCount++;
        }
      }
    });

    // Формируем сообщение в зависимости от количества правильных ответов
    if (correctCount === this.examQuestions.length) {
      this.resultMessage = `Поздравляю! Вы ответили правильно на все ${correctCount} вопроса.`;
    } else {
      this.resultMessage = `Вы ответили правильно на ${correctCount} из ${this.examQuestions.length} вопросов.`;
    }
    this.result = correctCount; // Сохраняем результат
    try {
      await submitTest({ testId: this.testId, answers: this.answers });
    } catch (error) {
      this.resultMessage = `${this.resultMessage} Результат не удалось сохранить на сервере.`;
    }
  },
  goToPersonalAccount() {
    this.$router.push({path: '/personalaccount' })
  },
}
}
  </script>
  
  <style lang="less">
  .exam-page {
    display: flex;
    justify-content: center;
    align-items: flex-start;
    padding: 20px;

  &__title{
    font-family: @font1;
    font-size: 30px;
  }
  
  &__container {
    max-width: 800px;
    width: 100%;
  }
  &__buttons{
    display: flex;
    gap: 50px;
  }
  
  .question {
    margin-bottom: 20px;
    font-family: @font1;
    font-size: 20px;
  }
  
  .option {
    display: flex;
    align-items: center;
    margin: 10px 0;
    font-family: @font3;
  }
  
  input[type="radio"] {
    margin-right: 10px;
  }
  
  label {
    font-size: 16px;
    cursor: pointer;
  }
}
  </style>
  
